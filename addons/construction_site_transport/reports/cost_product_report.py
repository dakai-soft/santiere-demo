# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ProjectTaskCostProductReport(models.Model):
    _inherit = "project.task.cost.product.report"

    def _cost_parts(self):
        # vehicles have no product: the cost stays without product, under its cost type
        return super()._cost_parts() + [self._cost_part(
            "transport", "project_task_transport", product="NULL::integer", categ="NULL::integer", parent_categ="NULL::integer",
            planned_qty="l.planned_kms", effective_qty="l.effective_kms",
        )]
