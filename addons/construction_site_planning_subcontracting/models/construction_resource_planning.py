# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models


class ConstructionResourcePlanning(models.Model):
    _inherit = "construction.resource.planning"

    product_id = fields.Many2one(
        "product.product", string="Subcontracted Product", readonly=True
    )

    def _planning_resource_columns(self):
        return super()._planning_resource_columns() + ["product_id"]

    def _planning_union_parts(self):
        return super()._planning_union_parts() + [
            {
                "resource_type": "subcontracting",
                "tag": 4,
                "table": "project_task_subcontracting",
                "date_start": "line.planned_date_start",
                "date_stop": "line.planned_date_end",
                "planned_hours": "COALESCE(t.allocated_hours, 0)",
                "columns": {"product_id": "line.product_id"},
            }
        ]

    def _planning_source_models(self):
        models_map = super()._planning_source_models()
        models_map["subcontracting"] = "project.task.subcontracting"
        return models_map

    def _planning_resource_name(self):
        name = super()._planning_resource_name()
        if self.resource_type == "subcontracting":
            name = self.product_id.display_name or name
        return name

    @api.depends("product_id.name")
    def _compute_display_name(self):
        return super()._compute_display_name()
