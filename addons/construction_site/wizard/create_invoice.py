from odoo import api, fields, models
from odoo.tools.translate import _
import logging
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class MakeInvoice(models.Model):
    _name = "project.site.invoice"
    _description = _("Settlement/invoicing")
    _rec_name = "task_id"

    state = fields.Selection([
        ('draft', 'Draft'),
        ('open', 'Open'),
        ('done', 'Done'),
        ('cancel', 'Cancel'),
        ],_("State"), default="draft")
    company_id = fields.Many2one("res.company", related="project_id.company_id", string="Company", store=True)
    task_id = fields.Many2one("project.task", _("Parent Task"))
    project_id = fields.Many2one("project.project", _("Project"))
    task_ids = fields.Many2many(comodel_name="project.task",
                                relation="project_site_invoicing_task_rel",
                                column1="project_site_procurement_id",
                                column2="task_id",
                                string=_("Invoicing tasks"))
    stock_picking_ids = fields.Many2many("stock.picking")
    invoice_id = fields.Many2one("account.move")
    invoicing_type = fields.Selection([
            ('syntetic',_("Syntetic")),
            ('detailed', _("Detailed"))
            ], string=_("Invoice Method"), default='syntetic', required=True)

    def default_get(self, field_list):
        res = super(MakeInvoice, self).default_get(field_list)
        task = project = None
        if res.get('task_id', None):
            task = self.env['project.task'].browse(res.get('task_id'))
        if res.get('project_id', None):
            project = self.env['project.project'].browse(res.get('project_id'))
        if task or project:
            res['task_ids'] = self._colect_tasks(task_id=task, project_id=project)
        return res
        
    def _is_task_invoiced(self, task):
        """Sarcina are deja o factură client (în ciornă sau validată).
        Facturile anulate nu contează: sarcina se poate factura din nou."""
        return any(
            move.move_type in self.env['account.move'].get_sale_types() and move.state != 'cancel'
            for move in task.account_move_line_ids.move_id
        )

    def _colect_project_subtask(self, task):
        """Sarcinile-frunză nefacturate din arborele lui `task`."""
        if not task.child_ids:
            return task if not self._is_task_invoiced(task) else self.env['project.task']
        return self.env['project.task'].union(*map(self._colect_project_subtask, task.child_ids))

    def _colect_tasks(self, task_id=None, project_id=None):
        task_ids = []
        if task_id:
            task_ids = self._colect_project_subtask(task_id).ids
        elif project_id:
            task_ids = project_id.task_ids.ids
        return [(6, 0, task_ids)]

    @api.onchange('task_ids')
    def _onchangeTask2Pickings(self):
        picking_ids = []

        if self.task_ids:
            project = self.task_ids.mapped("project_id")[0]
            stock_type = None
            if project.invoice_method=='consume':
                stock_type = 'stock_consume_ids'
            elif project.invoice_method in ['received','planned']:
                stock_type = 'stock_receive_ids'
            stock_move_flow = f"task_product_ids.{stock_type}.picking_id"
            picking_ids = self.task_ids.mapped(stock_move_flow).filtered(lambda x: x.checkIfTrue() == False).ids
        self.stock_picking_ids = [(6, 0, picking_ids)]

    def executeInvoicing(self):
        if not self.project_id.partner_id:
            raise UserError(_("Custommer is required on project"))
        inv = self._create_invoice()
        self.stock_picking_ids.write({'construction_invoice_id': inv.id})
        return True

    def _create_invoice(self):
        invoice_vals = self._prepare_invoice_values()
        
        invoice = self.env['account.move'].with_company(self.project_id.company_id)\
            .sudo().create(invoice_vals).with_user(self.env.uid)
        invoice.message_post_with_source('mail.message_origin_link',
                    render_values={'self': invoice, 'origin': self.project_id},
                    subtype_id=self.env.ref('mail.mt_note').id)
        self.invoice_id = invoice.id
        self.state = 'open'
        return invoice

    # ------------------------------------------------------------------
    # Direction seams
    #
    # These helpers isolate every decision that varies with the direction
    # of the settlement (customer invoice vs. vendor bill). They return the
    # customer/income behaviour here; a bridge module can override them to
    # add a supplier/cost direction without rewriting the invoice builders.
    # ------------------------------------------------------------------
    def _get_move_type(self):
        """account.move type produced by this settlement."""
        return 'out_invoice'

    def _get_invoice_partner(self):
        """Partner the generated move is issued to/from."""
        return self.project_id.partner_id

    def _get_currency(self):
        """Currency of the generated move."""
        return self.project_id.pricelist_id.currency_id

    def _get_line_taxes(self, product=False):
        """Taxes applied on an invoice line.

        The product's customer taxes take precedence, so the VAT rate is
        determined per article (a construction execution may be 11% or 21%);
        the company default sale tax is only a fallback for lines that carry
        no product or whose product has no taxes configured for this company.
        """
        self.ensure_one()
        company = self.project_id.company_id or self.env.company
        taxes = self.env["account.tax"]
        if product:
            taxes = product.taxes_id.filtered(
                lambda t: not t.company_id or t.company_id == company
            )
        if not taxes:
            taxes = company.account_sale_tax_id
        return taxes.ids

    def _prepare_invoice_values(self):
        project = self.project_id
        partner = self._get_invoice_partner()
        line_values = self._createInvLines()
        invoice_vals = {
            'ref': partner.name,
            'move_type': self._get_move_type(),
            'invoice_origin': project.name,
            'invoice_user_id': project.user_id.id,
            'partner_id': partner.id,
            'partner_shipping_id': partner.id,
            'currency_id': self._get_currency().id,
            'payment_reference': project.name,
            'invoice_line_ids': line_values,
        }
        return invoice_vals

    def _createInvLines(self):
        res = []
        if self.invoicing_type=='syntetic':
            res += [
            (0, 0, {
                'name': task.name,
                'price_unit': task.planned_revenue,
                'quantity': 1.0,
                'product_id': task.sale_line_id.product_id.id if task.sale_line_id else False,
                'product_uom_id': self.project_id.sale_line_id.product_uom_id.id,
                'tax_ids': [(6, 0, self._get_line_taxes(task.sale_line_id.product_id if task.sale_line_id else False))],
                'project_id': task.project_id.id,
                'task_id': task.id,
                'synthetic_project_task_product_ids': [(6, 0, task.task_product_ids.filtered(lambda x: x.to_invoice_qty > 0).ids)],
                'sale_line_ids': [(6, 0, task.sale_line_id.ids)],
                'analytic_distribution': {
                    self.project_id.analytic_account_id.id: 100
                },
            }) for task in self.task_ids]
        elif self.invoicing_type=='detailed':
            res += [
            (0, 0, {
                'name': task.name,
                'price_unit': task.planned_revenue,
                'quantity': 1.0,
                'product_id': task.sale_line_id.product_id.id if task.sale_line_id else False,
                'product_uom_id': self.project_id.sale_line_id.product_uom_id.id,
                'tax_ids': [(6, 0, self._get_line_taxes(task.sale_line_id.product_id if task.sale_line_id else False))],
                'project_id': task.project_id.id,
                'task_id': self.task_id.id,
                'synthetic_project_task_product_ids': [(6, 0, task.task_product_ids.filtered(lambda x: x.to_invoice_qty > 0).ids)],
                'sale_line_ids': [(6, 0, self.task_id.sale_line_id.ids)],
                'analytic_distribution': {
                    self.project_id.analytic_account_id.id: 100
                },
            }) for task in self.task_ids if task.planned_revenue > 0 and not task.child_ids]

        return res
    
    def check_state(self, force_signal=None):
        for s in self:
            if force_signal=='unlink':
                s.state = 'draft'
                continue
            
            state = (s.invoice_id.state, s.invoice_id.payment_state)
            if state[0] == 'cancel':
                s.state = 'cancel'
            elif state[0] == 'posted':
                if state[1] in ('paid', 'in_payment', 'reversed'):
                    s.state = 'done'
                else:
                    s.state = 'open'
                
    def unlink(self):
        if any([x=='posted' for x in self.mapped("invoice_id.state")]):
            raise UserError(_("You cannot unlink %s if you have posted invoice") % self._description)
        return super(MakeInvoice, self).unlink()
