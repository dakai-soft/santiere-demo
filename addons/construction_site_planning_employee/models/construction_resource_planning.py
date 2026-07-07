# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models


class ConstructionResourcePlanning(models.Model):
    _inherit = "construction.resource.planning"

    employee_id = fields.Many2one("hr.employee", string="Employee", readonly=True)
    hr_department_id = fields.Many2one(
        "hr.department", string="Department", readonly=True
    )

    def _planning_resource_columns(self):
        return super()._planning_resource_columns() + [
            "employee_id",
            "hr_department_id",
        ]

    def _planning_union_parts(self):
        return super()._planning_union_parts() + [
            {
                "resource_type": "employee",
                "tag": 2,
                "table": "project_task_employee",
                "date_start": "line.planned_date_start",
                "date_stop": "line.planned_date_end",
                "planned_hours": "line.planned_hours",
                "columns": {
                    "employee_id": "line.employee_id",
                    "hr_department_id": "line.hr_department_id",
                },
            }
        ]

    def _planning_source_models(self):
        models_map = super()._planning_source_models()
        models_map["employee"] = "project.task.employee"
        return models_map

    def _planning_resource_name(self):
        name = super()._planning_resource_name()
        if self.resource_type == "employee":
            name = self.employee_id.name or self.hr_department_id.name or name
        return name

    @api.depends("employee_id.name", "hr_department_id.name")
    def _compute_display_name(self):
        return super()._compute_display_name()
