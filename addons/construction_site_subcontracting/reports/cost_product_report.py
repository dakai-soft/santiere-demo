# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ProjectTaskCostProductReport(models.Model):
    _inherit = "project.task.cost.product.report"

    def _cost_parts(self):
        # no planned date on the line
        return super()._cost_parts() + [self._cost_part(
            "subcontracting", "project_task_subcontracting", date="NULL::date",
            vendor="pol.partner_id",
            joins="LEFT JOIN purchase_order_line pol ON pol.id = l.purchase_order_line_id",
        )]
