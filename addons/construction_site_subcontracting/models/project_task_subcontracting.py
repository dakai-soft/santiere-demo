from odoo import api, fields, models, _
from odoo.tools import get_lang
from datetime import datetime
import logging

class TaskSubcontracting(models.Model):
    _name = "project.task.subcontracting"
    _description = "Subcontracting linked to Site Work"
    _order = "sequence,id"

    ord = fields.Integer(compute="_genOrd")
    sequence = fields.Integer()
    task_id = fields.Many2one("project.task", string=_("Task"), ondelete="cascade")
    company_id = fields.Many2one("res.company", related="task_id.company_id", store=True, index=True)
    product_id = fields.Many2one("product.product", string=_("Product"), copy=False, required=True)

    planned_cost_unit = fields.Integer(string="Planned unit cost")
    effective_cost_unit = fields.Integer(string="Effective unit cost")
    planned_qty = fields.Float(string=_("Planned Qty"))
    effective_qty = fields.Float(string=_("Effective Qty"))

    planned_cost = fields.Float(
        string=_("Planned Cost"), compute="_compute_planned_cost", store=True
    )
    planned_cost_company = fields.Float(compute="_compute_planned_cost", store=True)
    effective_cost = fields.Float(
        string=_("Effective Cost"), compute="_compute_effective_cost", store=True
    )
    effective_cost_company = fields.Float(compute="_compute_effective_cost", store=True)
    currency_id = fields.Many2one(related="task_id.currency_id")
    analytic_account_line_id = fields.Many2one('account.analytic.line', ondelete="cascade")
    purchase_order_line_id = fields.Many2one("purchase.order.line", _("Task subcontracting"), ondelete="cascade")
    name = fields.Text(
            string='Description', compute='_compute_name', store=True, readonly=False)
    remarks = fields.Text(string='Remarks', readonly=False)
    task_edit_price = fields.Boolean(
        related='task_id.project_id.task_edit_price',
        string='Task Edit Price',
        store=True,
    )
    budget_line_id = fields.Many2one('project.cashflow.budget.line', copy=False, ondelete='cascade')
    
    @api.depends('product_id')
    def _compute_name(self):
        for line in self:
            if not line.product_id:
                continue

            product_ctx = {'seller_id': None, 'partner_id': None, 'lang': get_lang(line.env, line.task_id.project_id.partner_id.lang).code}
            line_without_seller = line.product_id.with_context(product_ctx)
            line.name = line._get_product_purchase_description(line_without_seller) 
                    
    def _get_product_purchase_description(self, product_lang):
        self.ensure_one()
        name = product_lang.display_name
        if product_lang.description_purchase:
            name += '\n' + product_lang.description_purchase

        return name

    def _genOrd(self):
        def Convert(tup, di):
            for a, b in tup:
                di.setdefault(a, []).append(b)
            return di

        task_ids = self.filtered(lambda x: isinstance(x.id, int)).mapped("task_id.id")
        dids = {}
        if task_ids:
            self._cr.execute(
                "SELECT id, task_id from project_task_subcontracting where task_id in %s order by sequence,id",
                (tuple(task_ids),)
            )
            ids = [(task_id, i) for i, task_id in self._cr.fetchall()]
            Convert(ids, dids)
        for s in self:
            if dids.get(s.task_id.id, None):
                s.ord = dids.get(s.task_id.id).index(s.id) + 1
            else:
                s.ord = 0

    def convert_price(self, price, from_currency, date=None):
        date = date or fields.Date.today()
        if self.currency_id != from_currency:
            return from_currency._convert(
                price,
                self.currency_id,
                self.task_id.company_id or self.env.company,
                date,
            )
        return price

    def convert_company(self, price, from_currency, date=None):
        date = date or fields.Date.today()
        company = self.task_id.company_id or self.env.company
        target = company.currency_id
        if from_currency and from_currency != target:
            return from_currency._convert(price, target, company, date)
        return price

    @api.depends("planned_qty", "planned_cost_unit", "task_edit_price")
    def _compute_planned_cost(self):
        for task_subcontracting in self:
            if task_subcontracting.task_edit_price:
                task_subcontracting.planned_cost = 0
                task_subcontracting.planned_cost_company = 0
            else:
                task_subcontracting.planned_cost = (
                        -1 * task_subcontracting.planned_qty * task_subcontracting.planned_cost_unit
                )
                task_subcontracting.planned_cost_company = -1 * task_subcontracting.planned_qty * task_subcontracting.convert_company(
                    task_subcontracting.planned_cost_unit, task_subcontracting.currency_id, task_subcontracting.task_id.create_date)
                
    @api.onchange('planned_cost')
    def _onchange_cost(self):
        for line in self:
            if line.task_edit_price:
                line.planned_cost = (-1) * line.planned_cost

    @api.depends("purchase_order_line_id.qty_invoiced",
                 "purchase_order_line_id.price_unit",
                 "purchase_order_line_id.currency_id")
    def _compute_effective_cost(self):
        for task_subcontracting in self:
            pol = task_subcontracting.purchase_order_line_id
            qty = pol.qty_invoiced
            # pol.price_unit is expressed in the purchase order currency;
            # convert it to the task/project currency so a RON subcontracting
            # order is not mixed as-is into an EUR project.
            if pol and pol.currency_id:
                unit = task_subcontracting.convert_price(
                    pol.price_unit, pol.currency_id, pol.order_id.date_order)
                unit_company = task_subcontracting.convert_company(
                    pol.price_unit, pol.currency_id, pol.order_id.date_order)
            else:
                unit = pol.price_unit
                unit_company = pol.price_unit
            cost = -1 * unit * qty
            task_subcontracting.effective_cost = cost
            task_subcontracting.effective_cost_company = -1 * unit_company * qty
            task_subcontracting.effective_qty = qty
            task_subcontracting.effective_cost_unit = cost / qty if qty else 0.0

    def syncAnalyticLines(self):
        # The subcontracting quantity is expressed in the UNIT OF MEASURE
        # of the subcontracted product (a real uom.uom record, not a
        # product template id).
        for subcontracting in self:
            uom_id = subcontracting.product_id.uom_id.id or False
            analytic_account_line_id = subcontracting.analytic_account_line_id
            if not analytic_account_line_id:
                subcontracting.analytic_account_line_id = analytic_account_line_id.create({
                    'name': _('Subcontracting %s') % subcontracting.product_id.name,
                    'unit_amount': subcontracting.effective_qty,
                    'product_uom_id': uom_id,
                    'amount': subcontracting.effective_cost,
                    'account_id': subcontracting.task_id.project_id.account_id.id
                })
            else:
                analytic_account_line_id.write({
                    'unit_amount': subcontracting.effective_qty,
                    'amount': subcontracting.effective_cost,
                    'product_uom_id': uom_id,
                })

    def _incrementParentTask(self, tasks=None):
        if tasks:
            tasks._incrementCostTask()
        else:
            self.mapped("task_id")._incrementCostTask()

    @api.model_create_multi
    def create(self, values):
        records = super(TaskSubcontracting, self).create(values)
        for res in records:
            budget_line = self.env['project.cashflow.budget.line'].create({
                'name': res.product_id.display_name,
                'task_id': res.task_id.id,
                'project_id': res.task_id.project_id.id,
                'date': datetime.today().strftime('%Y-%m-%d'),
                'category': 'subcon',
                'amount': res.planned_cost,
                'type': 'expense',
                'subcontracting_id': res.id
            })
            res.budget_line_id = budget_line.id
        records.syncAnalyticLines()
        records._incrementParentTask()
        return records

    def write(self, values):
        res = super(TaskSubcontracting, self).write(values)
        if res:
            for rec in self:
                if rec.budget_line_id:
                    rec.budget_line_id.write({
                        'name': rec.product_id.display_name,
                        'task_id': rec.task_id.id,
                        'project_id': rec.task_id.project_id.id,
                        'date': datetime.today().strftime('%Y-%m-%d'),
                        'category': 'subcon',
                        'amount': rec.planned_cost,
                        'type': 'expense',
                        'subcontracting_id': rec.id
                    })
        self.syncAnalyticLines()
        self._incrementParentTask()
        return res

    def unlink(self):
        tasks = self.mapped("task_id")
        budget_line_ids = self.mapped('budget_line_id')
        budget_line_ids.unlink()
        return super(TaskSubcontracting, self).unlink()
        self._incrementParentTask(tasks=tasks)
