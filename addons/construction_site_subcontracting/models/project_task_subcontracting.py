from odoo import api, fields, models, _
from odoo.tools.misc import clean_context
from odoo.tools import get_lang
import logging

class TaskSubcontracting(models.Model):
    _name = "project.task.subcontracting"
    _description = "Subcontracting linked to Site Work"
    _order = "sequence,id"
    _inherit = ["currency.mixin", "project.task.cashflow.mixin"]
    # planned_cost itself must convert too, not just planned_cost_unit: with
    # task_edit_price, _compute_planned_cost deliberately leaves a manually
    # set total untouched (see its own comment), so nothing would otherwise
    # convert it -- it would keep its old-currency number, now silently
    # misread as the new currency. Same reasoning as
    # project.task.product's unit_cost_override.
    _price_fields = ["planned_cost_unit", "planned_cost", "effective_cost_unit", "effective_cost"]
    _effective_price_fields = ["effective_cost_unit","effective_cost"]
    _cashflow_category = "subcon"
    _cashflow_link_field = "subcontracting_id"
    # Subcontractarea nu are dată proprie: se planifică pe orizontul sarcinii.
    _cashflow_date_field = None

    # Currency-change preview metadata (see currency.mixin)
    _preview_qty_field = "planned_qty"
    _preview_unit_cost_field = "planned_cost_unit"
    _preview_total_cost_field = "planned_cost"

    @property
    def _effective_conversion_date(self):
        date = self.purchase_order_line_id.order_id.date_order
        return fields.Date.to_date(date) if date else super()._effective_conversion_date

    ord = fields.Integer(compute="_genOrd")
    sequence = fields.Integer()
    task_id = fields.Many2one("project.task", string="Task", ondelete="cascade")
    project_id = fields.Many2one("project.project", related="task_id.project_id")
    company_id = fields.Many2one("res.company", related="task_id.company_id", store=True, index=True)
    product_id = fields.Many2one("product.product", string="Product", copy=False, required=True)

    # Float, not Integer: a unit cost of 7.8 lei is a unit cost of 7.8 lei,
    # and rounding it to 8 on the way in silently moved every planned total.
    planned_cost_unit = fields.Float(string="Planned Unit Cost")
    effective_cost_unit = fields.Float(string="Effective Unit Cost")
    planned_qty = fields.Float(string="Planned Qty")
    effective_qty = fields.Float(string="Effective Qty")

    planned_cost = fields.Float(
        string="Planned Cost", compute="_compute_planned_cost", store=True,
        # readonly=False is what actually makes the cost editable with
        # task_edit_price. Without it Odoo treats the field as a readonly
        # computed field, and then: an onchange on an existing line recomputes
        # it instead of taking the value from the record being edited (see
        # Field.__get__, "new record w/ origin"), which falls back to 0 because
        # the compute below deliberately assigns nothing; and create()/write()
        # do not protect the value, so what the user typed is recomputed away.
        readonly=False,
    )
    planned_cost_company = fields.Float(compute="_compute_planned_cost_company", store=True)
    effective_cost = fields.Float(
        string="Effective Cost", compute="_compute_effective_cost", store=True
    )
    effective_cost_company = fields.Float(compute="_compute_effective_cost", store=True)
    currency_id = fields.Many2one(related="task_id.currency_id")
    analytic_account_line_id = fields.Many2one('account.analytic.line', ondelete="cascade")
    purchase_order_line_id = fields.Many2one("purchase.order.line", "Purchase Order Line", ondelete="cascade")
    name = fields.Text(
            string='Description', compute='_compute_name', store=True, readonly=False)
    remarks = fields.Text(string='Remarks', readonly=False)
    task_edit_price = fields.Boolean(
        related='task_id.project_id.task_edit_price',
        string='Task Edit Price',
        store=True,
    )
    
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


    def convert_company(self, price, from_currency, date=None):
        date = date or fields.Date.today()
        company = self.task_id.company_id or self.env.company
        target = company.currency_id
        if from_currency and from_currency != target:
            return from_currency._convert(price, target, company, date)
        return price

    @api.depends("planned_qty", "planned_cost_unit", "task_edit_price")
    def _compute_planned_cost(self):
        for line in self:
            if line.task_edit_price:
                # Costul introdus manual își păstrează valoarea stocată.
                line.planned_cost = line.planned_cost
            else:
                line.planned_cost = -1 * line.planned_qty * line.planned_cost_unit

    @api.depends("planned_cost", "task_id.create_date")
    def _compute_planned_cost_company(self):
        for line in self:
            line.planned_cost_company = line.convert_company(
                line.planned_cost, line.currency_id, line.task_id.create_date)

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
            qty, amount = subcontracting._analytic_cost_to_book()
            analytic_account_line_id = subcontracting.analytic_account_line_id
            if not analytic_account_line_id:
                # Fără valorile implicite din context: `default_project_id`
                # de pe task ar face din linie un pontaj, iar `hr_timesheet`
                # i-ar recalcula suma din costul orar al angajatului.
                subcontracting.analytic_account_line_id = analytic_account_line_id.with_context(
                    clean_context(self.env.context)).create({
                    'name': _('Subcontracting %s') % subcontracting.product_id.name,
                    'unit_amount': qty,
                    'product_uom_id': uom_id,
                    'amount': amount,
                    'account_id': subcontracting.task_id.project_id.account_id.id
                })
            else:
                analytic_account_line_id.sudo().write({
                    'unit_amount': qty,
                    'amount': amount,
                    'product_uom_id': uom_id,
                })

    def _analytic_cost_to_book(self):
        """Cantitatea și costul efectiv (moneda companiei, ca `amount` pe linia
        analitică) pe care facturile achiziției nu le pun deja pe contul
        analitic al proiectului; altfel costul ar apărea de două ori."""
        self.ensure_one()
        cost = self.effective_cost_company
        account = self.task_id.project_id.account_id
        booked = sum(self.purchase_order_line_id.invoice_lines.filtered(
            lambda line: line.parent_state == 'posted'
        ).analytic_line_ids.filtered(
            lambda line: line.account_id == account
        ).mapped('amount'))
        amount = cost - booked
        qty = self.effective_qty * amount / cost if cost else 0.0
        return qty, amount

    def _incrementParentTask(self, tasks=None):
        if tasks:
            tasks._incrementCostTask()
        else:
            self.mapped("task_id")._incrementCostTask()

    def _cashflow_name(self):
        return self.product_id.display_name

    @api.model_create_multi
    def create(self, values):
        records = super(TaskSubcontracting, self).create(values)
        records._create_budget_lines()
        records.syncAnalyticLines()
        records._incrementParentTask()
        return records

    def write(self, values):
        res = super(TaskSubcontracting, self).write(values)
        self._sync_budget_lines()
        self.syncAnalyticLines()
        self._incrementParentTask()
        return res

    def unlink(self):
        tasks = self.mapped("task_id")
        analytic_lines = self.sudo().mapped('analytic_account_line_id')
        res = super().unlink()
        # Linia analitică nu cade în cascadă (cheia e pe subcontractare):
        # fără asta rămâne orfană, cu tot cu costul efectiv.
        analytic_lines.unlink()
        # self._incrementParentTask(tasks=tasks)
        return res


class ProjectTaskSubcontractingCategory(models.Model):
    _name = "project.task.subcontracting"
    _inherit = ["project.task.subcontracting", "construction.site.product.category.snapshot"]
