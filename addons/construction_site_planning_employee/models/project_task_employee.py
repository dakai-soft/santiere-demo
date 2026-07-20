# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _


class TaskEmployees(models.Model):
    _name = "project.task.employee"
    _inherit = ["project.task.employee", "construction.planning.mixin"]

    project_id = fields.Many2one(
        related="task_id.project_id", store=True, index=True
    )

    def _planning_calendar(self):
        # The labor is laid out on the WORKING SCHEDULE of the employee;
        # lines without an employee (department level) use the company
        # schedule.
        self.ensure_one()
        return (
            self.employee_id.resource_calendar_id
            or super()._planning_calendar()
        )

    @api.depends(
        "planned_date", "planned_hours", "employee_id.resource_calendar_id"
    )
    def _compute_planned_dates(self):
        return super()._compute_planned_dates()

    @api.depends(
        "employee_id.name", "hr_department_id.name", "description", "task_id.name"
    )
    def _compute_display_name(self):
        for line in self:
            name = (
                line.employee_id.name
                or line.hr_department_id.name
                or line.description
                or _("Employee")
            )
            if line.task_id:
                name = "%s · %s" % (name, line.task_id.name)
            line.display_name = name
