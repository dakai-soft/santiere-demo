# Copyright 2022 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _

class TaskEmployees(models.Model):
    _name = "project.task.employee"
    _inherit = ["currency.mixin", "project.task.cashflow.mixin"]
    _description = "Employees linked to Site Work"
    _order = "sequence,id"

    _price_fields = ["unit_cost_override","hourly_cost"]
    _cashflow_category = "labor"
    _cashflow_link_field = "employee_id"

    # Currency-change preview metadata (see currency.mixin).
    _preview_qty_field = "planned_hours"
    _preview_unit_cost_field = "hourly_cost"
    _preview_total_cost_field = "planned_cost"

    def _preview_item_name(self):
        self.ensure_one()
        return self.employee_id.display_name or self.hr_department_id.display_name

    def _effective_timesheets(self):
        """Same employee/department/catch-all split used by
        _compute_effective_cost, so the acquisition date below is rated
        against the exact timesheets that fund the effective cost."""
        self.ensure_one()
        if self.employee_id:
            return self.task_id.timesheet_ids.filtered(
                lambda x: x.employee_id.id == self.employee_id.id
            )
        if self.hr_department_id:
            return self.task_id.timesheet_ids.filtered(
                lambda x: x.employee_id.department_id.id == self.hr_department_id.id
            )
        return self.task_id.timesheet_ids.filtered(
            lambda x:
                x.employee_id.id not in self.task_id.mapped('task_employee_ids.employee_id').ids and
                x.employee_id.department_id.id not in self.task_id.mapped('task_employee_ids.hr_department_id').ids
        )

    @property
    def _effective_conversion_date(self):
        timesheets = self._effective_timesheets()
        if timesheets:
            return max(timesheets.mapped('date'))
        return super()._effective_conversion_date

    ord = fields.Integer(compute="_genOrd")
    sequence = fields.Integer()
    task_id = fields.Many2one("project.task", string="Task", ondelete="cascade")
    project_id = fields.Many2one("project.project", related="task_id.project_id")
    company_id = fields.Many2one("res.company", related="task_id.company_id", store=True, index=True)
    employee_id = fields.Many2one("hr.employee", string="Employee", copy=False)
    hr_department_id = fields.Many2one("hr.department", string="Department", copy=False)
    currency_id = fields.Many2one(related="employee_id.currency_id")
    task_company_currency_id = fields.Many2one(related="task_id.currency_id")
    # The employee's (or department's) hourly cost, an HR figure: restricted
    # like hr.employee.hourly_cost. The stored computes read it as sudo.
    hourly_cost = fields.Monetary(
        compute="_compute_hourly_cost", store=True, groups="hr.group_hr_user"
    )
    hourly_cost_company = fields.Float(
        compute="_compute_hourly_cost", store=True, groups="hr.group_hr_user"
    )
    # Each currency switch logs the from/to of every price field, hourly_cost
    # included. Not copied: a non-HR user copying a task could not write it.
    conversion_history = fields.Json(groups="hr.group_hr_user", copy=False)

    unit_cost_override = fields.Float(
        string="Planned Hourly Cost Given",
        copy=False,
        help="Hourly cost named by the plan this line came from, instead of "
             "the one the employee or the department carries. Zero means no "
             "cost was named.",
        # hourly_cost is computed from the resource, so a value written into it
        # is recomputed away. A named cost lives here and the compute reads it.
    )

    planned_date = fields.Date(string="Planned Date", copy=False,)
    linked_timesheet_ids = fields.One2many(
        'account.analytic.line', 'task_employee_id', string="Linked Timesheets")
    planned_hours = fields.Float(string="Planned Hours", copy=False,)
    planned_cost = fields.Float(
        string="Planned Cost", compute="_compute_planned_cost", store=True
    )
    planned_cost_company = fields.Float(compute="_compute_planned_cost", store=True)

    effective_hours = fields.Float(
        string="Effective Hours", compute="_compute_effective_cost", store=True
    )
    effective_cost = fields.Float(
        string="Effective Cost", compute="_compute_effective_cost", store=True
    )
    effective_cost_company = fields.Float(compute="_compute_effective_cost", store=True)
    manual_effective_hours = fields.Float(string="Over-time Hours")
    description = fields.Char(string="Description")

    @api.onchange('hr_department_id')
    def _change_departament(self):
        if self.employee_id.department_id.id != self.hr_department_id.id:
            self.employee_id = False
        res = {
            'domain':{
                'employee_id': [],
                },
            }
        if self.hr_department_id:
            res = {
                'domain':{
                    'employee_id': [('department_id','=',self.hr_department_id.id)],
                    },
                }
        return res

    @api.onchange('employee_id')
    def _change_employee(self):
        if self.employee_id:
            self.hr_department_id = self.employee_id and self.employee_id.department_id.id or False


    def _genOrd(self):
        def Convert(tup, di):
            for a, b in tup:
                di.setdefault(a, []).append(b)
            return di

        task_ids = self.filtered(lambda x: isinstance(x.id, int)).mapped("task_id.id")
        dids = {}
        if task_ids:
            self._cr.execute(
                "SELECT id, task_id from project_task_employee where task_id in %s order by sequence,id",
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
        if self.task_id.currency_id != from_currency:
            return from_currency._convert(
                price,
                self.task_id.currency_id,
                self.task_id.company_id or self.env.company,
                date,
            )
        return price

    @api.private
    def convert_all_prices(self, date=None):
        # hourly_cost is an HR field, but its conversion belongs to the
        # project's currency switch, which a site manager runs: sudo only past
        # the caller's own write access on the lines.
        self.check_access('write')
        return super(TaskEmployees, self.sudo()).convert_all_prices(date=date)

    def convert_company(self, price, from_currency, date=None):
        date = date or fields.Date.today()
        company = self.task_id.company_id or self.env.company
        target = company.currency_id
        if from_currency and from_currency != target:
            return from_currency._convert(price, target, company, date)
        return price

    @api.depends("planned_hours", "hourly_cost", "hourly_cost_company")
    def _compute_planned_cost(self):
        for task_empl in self:
            task_empl.planned_cost = -1 * task_empl.planned_hours * task_empl.hourly_cost
            task_empl.planned_cost_company = -1 * task_empl.planned_hours * task_empl.hourly_cost_company

    @api.depends(
        "employee_id",
        "employee_id.hourly_cost",
        "hr_department_id",
        "hr_department_id.hourly_cost",
        "task_id",
        "task_id.hourly_cost",
        "manual_effective_hours",
        "unit_cost_override",
    )
    def _compute_hourly_cost(self):
        for task_empl in self:
            if task_empl.unit_cost_override:
                # A price named by the plan, already in the task's currency
                # (same as hourly_cost itself) -- NOT task_empl.currency_id,
                # which is the employee's own resource currency and can
                # differ from the task/project currency.
                task_empl.hourly_cost = task_empl.unit_cost_override
                task_empl.hourly_cost_company = task_empl.convert_company(
                    task_empl.unit_cost_override,
                    task_empl.task_id.currency_id,
                    task_empl.task_id.create_date,
                )
                continue
            obj = task_empl.employee_id or task_empl.hr_department_id or task_empl.task_id
            hourly_cost = task_empl.convert_price(obj.hourly_cost, obj.company_id.currency_id, task_empl.task_id.create_date)
            task_empl.hourly_cost = hourly_cost
            task_empl.hourly_cost_company = task_empl.convert_company(obj.hourly_cost, obj.company_id.currency_id, task_empl.task_id.create_date)

    @api.model
    def _find_for_timesheet(self, timesheet):
        """Planificarea de care se leagă pontajul la creare: primul nivel din
        `_timesheet_candidates` cu o linie în luna pontajului."""
        for lines in self._timesheet_candidates(timesheet):
            line = lines._closest_in_month(timesheet.date)
            if line:
                return line
        return self.browse()

    @api.model
    def _timesheet_candidates(self, timesheet):
        """Liniile task-ului, pe niveluri: angajatul, apoi departamentul lui."""
        lines = timesheet.task_id.task_employee_ids
        employee = timesheet.employee_id
        return [
            lines.filtered(lambda line: line.employee_id == employee),
            lines.filtered(
                lambda line: not line.employee_id
                and line.hr_department_id
                and line.hr_department_id == employee.department_id
            ),
        ]

    def _closest_in_month(self, date):
        """Linia din luna datei: cea mai apropiată planificată până la dată,
        altfel cea mai apropiată de după."""
        lines = self.filtered(
            lambda line: line.planned_date
            and (line.planned_date.year, line.planned_date.month) == (date.year, date.month)
        ).sorted(lambda line: (line.planned_date, line.id))
        before = lines.filtered(lambda line: line.planned_date <= date)
        return before[-1:] or lines[:1]

    def _is_linked_timesheet(self, timesheet):
        """Linia pe angajat sau pe departament: pontajele legate la creare
        (`task_employee_id`). Linia pe rest: pontajele din ziua planificată."""
        self.ensure_one()
        if self.employee_id or self.hr_department_id:
            return timesheet.task_employee_id == self
        return timesheet.date == self.planned_date

    @api.depends("hourly_cost", "hourly_cost_company", "task_id.timesheet_ids", "planned_date",
                 "task_id.timesheet_ids.task_employee_id")
    def _compute_effective_cost(self):
        for task_empl in self:
            timesheet_hours = 0.0
            effective_cost = 0.0
            effective_cost_company = 0.0

            filtered_timesheets = task_empl._effective_timesheets().filtered(
                task_empl._is_linked_timesheet
            )

            for timesheet in filtered_timesheets:
                timesheet_hours += timesheet.unit_amount * timesheet.product_uom_id.relative_factor
                effective_cost += task_empl.convert_price(timesheet.amount, timesheet.currency_id, timesheet.date)
                effective_cost_company += task_empl.convert_company(timesheet.amount, timesheet.currency_id, timesheet.date)

            # effective_hours = total ore din timesheet-uri (nu += !)
            task_empl.effective_hours = int(round(timesheet_hours))

            # manual_effective_hours = overtime față de planned, minim 0
            task_empl.manual_effective_hours = max(0.0, task_empl.effective_hours - task_empl.planned_hours)

            # Costul fix dedus pentru orele înregistrate
            # effective_cost -= task_empl.hourly_cost * task_empl.effective_hours
            # effective_cost_company -= task_empl.hourly_cost_company * task_empl.effective_hours
            task_empl.effective_cost = effective_cost
            task_empl.effective_cost_company = effective_cost_company
    

    
    def _incrementParentTask(self, tasks=None):
        if tasks:
            tasks._incrementCostTask()
        else:
            self.mapped("task_id")._incrementCostTask()
            
    def _cashflow_name(self):
        return (self.employee_id.display_name or self.hr_department_id.display_name
                or self.description or _('Labor'))

    @api.model_create_multi
    def create(self, values):
        records = super(TaskEmployees, self).create(values)
        records._create_budget_lines()
        records._incrementParentTask()
        return records
    
    def write(self, values):
        res = super(TaskEmployees, self).write(values)
        # Linia din pontaj își primește linia de cash flow când i se planifică ore.
        self.filtered(lambda rec: not rec.budget_line_id)._create_budget_lines()
        self._sync_budget_lines()
        self._incrementParentTask()
        return res

    def _create_budget_lines(self):
        # Linia din pontaj, fără ore planificate, nu are linie de cash flow.
        return super(TaskEmployees, self.filtered("planned_hours"))._create_budget_lines()

    def unlink(self):
        if not self.env.context.get('skip_timesheet_sync'):
            all_timesheets = self.env['account.analytic.line']
            # căutarea fără drepturi pe pontaje (ca la calculul efectivului);
            # ștergerea rămâne cu drepturile utilizatorului
            for task_empl in self.sudo():
                all_timesheets |= task_empl._effective_timesheets()
            all_timesheets.with_env(self.env).with_context(skip_timesheet_sync=True).unlink()

        tasks = self.mapped("task_id")
        res = super().unlink()
        # self._incrementParentTask(tasks=tasks)
        return res
