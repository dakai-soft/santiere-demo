# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models


class ConstructionResourcePlanning(models.Model):
    _inherit = "construction.resource.planning"

    equipment_id = fields.Many2one(
        "maintenance.equipment", string="Equipment", readonly=True
    )

    def _planning_resource_columns(self):
        return super()._planning_resource_columns() + ["equipment_id"]

    def _planning_union_parts(self):
        return super()._planning_union_parts() + [
            {
                "resource_type": "equipment",
                "tag": 1,
                "table": "project_task_equipment",
                "date_start": "line.planned_date_start",
                "date_stop": "line.planned_date_end",
                "planned_hours": "line.planned_hours",
                "columns": {"equipment_id": "line.equipment_id"},
            }
        ]

    def _planning_source_models(self):
        models_map = super()._planning_source_models()
        models_map["equipment"] = "project.task.equipment"
        return models_map

    def _planning_resource_name(self):
        name = super()._planning_resource_name()
        if self.resource_type == "equipment":
            name = self.equipment_id.name or name
        return name

    @api.depends("equipment_id.name")
    def _compute_display_name(self):
        return super()._compute_display_name()
