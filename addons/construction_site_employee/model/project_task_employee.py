# Copyright 2022 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from datetime import datetime

class TaskEmployees(models.Model):
    _name = "project.task.employee"
    _description = "Employees linked to Site Work"
    _order = "sequence,id"

    ord = fields.Integer(compute="_genOrd")
    sequence = fields.Integer()
    task_id = fields.Many2one("project.task", string="Task", ondelete="cascade")
    company_id = fields.Many2one("res.company", related="task_id.company_id", store=True, index=True)
    employee_id = fields.Many2one("hr.employee", string="Employee", copy=False)
    hr_department_id = fields.Many2one("hr.department", string="Department", copy=False)
    currency_id = fields.Many2one(related="employee_id.currency_id")
    task_company_currency_id = fields.Many2one(related="task_id.currency_id")
    hourly_cost = fields.Monetary(compute="_compute_hourly_cost", store=True)
    hourly_cost_company = fields.Float(compute="_compute_hourly_cost", store=True)

    planned_date = fields.Date(string="Planned Date", copy=False,)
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
    budget_line_id = fields.Many2one('project.cashflow.budget.line', copy=False, ondelete='cascade')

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
        "manual_effective_hours"
    )
    def _compute_hourly_cost(self):
        for task_empl in self:
            obj = task_empl.employee_id or task_empl.hr_department_id or task_empl.task_id
            hourly_cost = task_empl.convert_price(obj.hourly_cost, obj.company_id.currency_id, task_empl.task_id.create_date)
            task_empl.hourly_cost = hourly_cost
            task_empl.hourly_cost_company = task_empl.convert_company(obj.hourly_cost, obj.company_id.currency_id, task_empl.task_id.create_date)

    @api.depends("hourly_cost", "hourly_cost_company", "task_id.timesheet_ids")
    def _compute_effective_cost(self):
        for task_empl in self:
            timesheet_hours = 0.0
            effective_cost = 0.0
            effective_cost_company = 0.0

            if task_empl.employee_id:
                timesheets = task_empl.task_id.timesheet_ids.filtered(
                    lambda x: x.employee_id.id == task_empl.employee_id.id
                )
            elif task_empl.hr_department_id:
                timesheets = task_empl.task_id.timesheet_ids.filtered(
                    lambda x: x.employee_id.department_id.id == task_empl.hr_department_id.id
                )
            else:
                timesheets = task_empl.task_id.timesheet_ids.filtered(
                    lambda x:
                        x.employee_id.id not in task_empl.task_id.mapped('task_employee_ids.employee_id').ids and
                        x.employee_id.department_id.id not in task_empl.task_id.mapped('task_employee_ids.hr_department_id').ids
                )
    
            for timesheet in timesheets:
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
            
    @api.model_create_multi
    def create(self, values):
        records = super(TaskEmployees, self).create(values)
        for res in records:
            budget_line = self.env['project.cashflow.budget.line'].create({
                'name': res.employee_id.name or res.hr_department_id.name
                        or res.description or _('Labor'),
                'task_id': res.task_id.id,
                'project_id': res.task_id.project_id.id,
                'date': datetime.today().strftime('%Y-%m-%d'),
                'category': 'labor',
                'amount': res.planned_cost,
                'type': 'expense',
                'employee_id': res.id
            })
            res.budget_line_id = budget_line.id
        records._incrementParentTask()
        return records
    
    def write(self, values):
        res = super(TaskEmployees, self).write(values)
        if res:
            for rec in self:
                if rec.budget_line_id:
                    rec.budget_line_id.write({
                        'name': rec.employee_id.display_name
                                or rec.hr_department_id.display_name
                                or rec.description or _('Labor'),
                        'task_id': rec.task_id.id,
                        'project_id': rec.task_id.project_id.id,
                        'date': datetime.today().strftime('%Y-%m-%d'),
                        'category': 'labor',
                        'amount': rec.planned_cost,
                        'type': 'expense',
                        'employee_id': rec.id
                    })
        self._incrementParentTask()
        return res
    
    def unlink(self):
        if not self.env.context.get('skip_timesheet_sync'):
            all_timesheets = self.env['account.analytic.line']
            for task_empl in self:
                if task_empl.employee_id:
                    timesheets = task_empl.task_id.timesheet_ids.filtered(
                        lambda x, te=task_empl: x.employee_id.id == te.employee_id.id
                    )
                elif task_empl.hr_department_id:
                    timesheets = task_empl.task_id.timesheet_ids.filtered(
                        lambda x, te=task_empl: x.employee_id.department_id.id == te.hr_department_id.id
                    )
                else:
                    assigned_emp_ids = task_empl.task_id.mapped('task_employee_ids.employee_id').ids
                    assigned_dep_ids = task_empl.task_id.mapped('task_employee_ids.hr_department_id').ids
                    timesheets = task_empl.task_id.timesheet_ids.filtered(
                        lambda x, eids=assigned_emp_ids, dids=assigned_dep_ids:
                            x.employee_id.id not in eids and
                            x.employee_id.department_id.id not in dids
                    )
                all_timesheets |= timesheets
            all_timesheets.with_context(skip_timesheet_sync=True).unlink()

        tasks = self.mapped("task_id")
        budget_line_ids = self.mapped('budget_line_id')
        res = super().unlink()
        budget_line_ids.unlink()
        # self._incrementParentTask(tasks=tasks)
        return res
