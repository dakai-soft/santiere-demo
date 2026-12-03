# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ProjectTaskCostProductReport(models.Model):
    _inherit = "project.task.cost.product.report"

    def _employee_product_sql(self):
        """Product of a labour line: none here; a module adding a product on the line
        (for instance the service of the trade) returns its column."""
        return "NULL::integer"

    def _employee_category_sql(self):
        """Category and parent category kept on a labour line with a product."""
        return "NULL::integer", "NULL::integer"

    def _cost_parts(self):
        categ, parent_categ = self._employee_category_sql()
        return super()._cost_parts() + [self._cost_part(
            "employee", "project_task_employee", product=self._employee_product_sql(),
            categ=categ, parent_categ=parent_categ,
            planned_qty="l.planned_hours", effective_qty="l.effective_hours",
        )]
