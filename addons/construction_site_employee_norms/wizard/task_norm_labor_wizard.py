# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class TaskNormLaborWizard(models.TransientModel):
    _name = "project.task.norm.labor.wizard"
    _description = "Plan Labor from Installation Norms"

    task_id = fields.Many2one("project.task", string="Task", required=True)
    normed_hours = fields.Float(
        related="task_id.material_normed_hours", string="Normed Hours"
    )
    worker_count = fields.Integer(
        string="Number of Workers",
        default=1,
        help="The normed hours are man-hours: they are split equally over "
             "the workers, one employee planning line per worker.",
    )
    hr_department_id = fields.Many2one("hr.department", string="Department")
    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        help="Optional. Only used when planning a single worker.",
    )
    planned_date = fields.Date(
        string="Planned Date", default=fields.Date.context_today, required=True
    )

    @api.onchange("employee_id")
    def _onchange_employee(self):
        if self.employee_id and self.employee_id.department_id:
            self.hr_department_id = self.employee_id.department_id

    def action_generate(self):
        self.ensure_one()
        if self.normed_hours <= 0:
            raise UserError(_(
                "The task has no normed hours: none of its planned "
                "materials carries an installation norm."
            ))
        if self.worker_count < 1:
            raise UserError(_("The number of workers must be at least 1."))
        hours_per_worker = round(self.normed_hours / self.worker_count, 2)
        values_list = []
        for _index in range(self.worker_count):
            values_list.append({
                "task_id": self.task_id.id,
                "hr_department_id": self.hr_department_id.id,
                "employee_id": (
                    self.employee_id.id if self.worker_count == 1 else False
                ),
                "planned_date": self.planned_date,
                "planned_hours": hours_per_worker,
                "description": _("Generated from installation norms"),
            })
        self.env["project.task.employee"].create(values_list)
        return {"type": "ir.actions.act_window_close"}
