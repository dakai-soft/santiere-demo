from odoo import api, fields, models, _
from odoo.tools.misc import clean_context


class TaskTransport(models.Model):
    _name = "project.task.transport"
    _inherit = ["currency.mixin", "project.task.cashflow.mixin"]
    _description = "Transports linked to Site Work"
    _order = "sequence,id"

    _price_fields = ["unit_cost_override","km_cost"]
    _effective_price_fields = ["km_cost"]
    _cashflow_category = "transport"
    _cashflow_link_field = "transport_id"

    @property
    def _effective_conversion_date(self):
        return self.planned_date or super()._effective_conversion_date

    ord = fields.Integer(compute="_genOrd")
    sequence = fields.Integer()
    task_id = fields.Many2one("project.task", string=_("Task"), ondelete="cascade")
    project_id = fields.Many2one("project.project", related="task_id.project_id")
    company_id = fields.Many2one("res.company", related="task_id.company_id", store=True, index=True)
    transport_id = fields.Many2one(
        "fleet.vehicle", string=_("Transport"), copy=True, required=True
    )
    km_cost = fields.Float(compute="_compute_km_cost", store=True)
    km_cost_company = fields.Float(compute="_compute_km_cost", store=True)

    unit_cost_override = fields.Float(
        string=_("Planned KM Cost Given"),
        copy=True,
        help="Cost per kilometre named by the plan this line came from, "
             "instead of the vehicle's own price. Zero means none was named.",
        # km_cost is computed from the vehicle, so a value written into it is
        # recomputed away. A named cost lives here and the compute reads it.
    )

    planned_date = fields.Date(string=_("Planned Date"), copy=True, )
    planned_kms = fields.Float(string=_("Planned KM"), copy=True, )

    effective_kms = fields.Float(string=_("Effective KM"), copy=True, )
    invoiced_hours = fields.Integer()
    planned_cost = fields.Float(
        string=_("Planned Cost"), compute="_compute_planned_cost", store=True
    )
    planned_cost_company = fields.Float(compute="_compute_planned_cost", store=True)
    effective_cost = fields.Float(
        string=_("Effective Cost"), compute="_compute_effective_cost", store=True
    )
    effective_cost_company = fields.Float(compute="_compute_effective_cost", store=True)
    currency_id = fields.Many2one(related="task_id.currency_id")
    price_unit = fields.Monetary(compute="_compute_prices", store=True)
    price_total_planned = fields.Monetary(compute="_compute_prices", store=True)
    price_total_received = fields.Monetary(compute="_compute_prices", store=True)
    analytic_account_line_id = fields.Many2one('account.analytic.line', ondelete="cascade")
    description = fields.Char(string='Description')
    remarks = fields.Text(string='Remarks', readonly=False)

    def _genOrd(self):
        def Convert(tup, di):
            for a, b in tup:
                di.setdefault(a, []).append(b)
            return di

        task_ids = self.filtered(lambda x: isinstance(x.id, int)).mapped("task_id.id")
        dids = {}
        if task_ids:
            self._cr.execute(
                "SELECT id, task_id from project_task_transport where task_id in %s order by sequence,id",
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

    @api.depends("planned_kms", "km_cost", "km_cost_company")
    def _compute_planned_cost(self):
        for task_transp in self:
            task_transp.planned_cost = (
                    -1 * task_transp.planned_kms * task_transp.km_cost
            )
            task_transp.planned_cost_company = (
                    -1 * task_transp.planned_kms * task_transp.km_cost_company
            )

    @api.depends("effective_kms", "km_cost", "km_cost_company")
    def _compute_effective_cost(self):
        for task_transp in self:
            task_transp.effective_cost = (
                    -1 * task_transp.effective_kms * task_transp.km_cost
            )
            task_transp.effective_cost_company = (
                    -1 * task_transp.effective_kms * task_transp.km_cost_company
            )

    @api.depends("transport_id", "transport_id.sale_km_price", "unit_cost_override")
    def _compute_km_cost(self):
        for s in self:
            if s.unit_cost_override:
                # A price named by the plan, already in the line's currency.
                s.km_cost = s.unit_cost_override
                s.km_cost_company = s.convert_company(
                    s.unit_cost_override, s.currency_id, s.task_id.create_date
                )
                continue
            s.km_cost = s.convert_price(s.transport_id.sale_km_price, s.transport_id.currency_id, s.task_id.create_date)
            s.km_cost_company = s.convert_company(s.transport_id.sale_km_price, s.transport_id.currency_id, s.task_id.create_date)

    @api.depends('km_cost', 'effective_kms', 'planned_kms')
    def _compute_prices(self):
        for s in self:
            punit = s.km_cost
            s.price_unit = punit
            s.price_total_planned = punit * s.planned_kms
            s.price_total_received = punit * s.effective_kms

    def syncAnalyticLines(self):
        self_sudo = self.sudo()
        # The transport quantity is recorded in kilometers, so the unit of
        # measure must be the KM uom (a real uom.uom record, not a product
        # template id).
        uom_km = self_sudo.env.ref('uom.product_uom_km', raise_if_not_found=False)
        uom_km_id = uom_km.id if uom_km else False
        for transport in self:
            analytic_account_line_id = transport.analytic_account_line_id
            if not analytic_account_line_id:
                # Fără valorile implicite din context: `default_project_id`
                # de pe task ar face din linie un pontaj, iar `hr_timesheet`
                # i-ar recalcula suma din costul orar al angajatului.
                transport.analytic_account_line_id = analytic_account_line_id.with_context(
                    clean_context(self.env.context)).create({
                    'name': _('Transport %s') % transport.transport_id.name,
                    'unit_amount': transport.effective_kms,
                    'product_uom_id': uom_km_id,
                    'amount': transport.effective_cost,
                    'account_id': transport.task_id.project_id.account_id.id
                })
            else:
                analytic_account_line_id.write({
                    'unit_amount': transport.effective_kms,
                    'amount': transport.effective_cost,
                    'product_uom_id': uom_km_id,
                })

    def _incrementParentTask(self, tasks=None):
        if tasks:
            tasks._incrementCostTask()
        else:
            self.mapped("task_id")._incrementCostTask()

    def _cashflow_name(self):
        return self.transport_id.display_name

    @api.model_create_multi
    def create(self, values):
        records = super(TaskTransport, self).create(values)
        records._create_budget_lines()
        records.syncAnalyticLines()
        records._incrementParentTask()
        return records

    def write(self, values):
        res = super(TaskTransport, self).write(values)
        self._sync_budget_lines()
        self.syncAnalyticLines()
        self._incrementParentTask()
        return res

    def unlink(self):
        tasks = self.mapped("task_id")
        analytic_line_ids = self.mapped('analytic_account_line_id').ids

        result = super(TaskTransport, self).unlink()

        if analytic_line_ids:
            self.env['account.analytic.line'].sudo().browse(analytic_line_ids).unlink()

        # self._incrementParentTask(tasks=tasks)
        return result

