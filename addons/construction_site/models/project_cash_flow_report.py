# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ProjectCashFlowReport(models.Model):
    _inherit = "project.cash.flow.report"

    def _invoiced_category_sql(self):
        """Factura unei linii de achiziție lansate din task: categoria liniei
        de buget a produsului din task (linie analitică → linia facturii →
        linia de achiziție → produsul din task → linia de buget)."""
        return f"""
            COALESCE((
                SELECT bl.category
                FROM project_task_product_purchase tpp
                JOIN project_task_product tp ON tp.id = tpp.task_product_id
                JOIN project_cashflow_budget_line bl ON bl.id = tp.budget_line_id
                WHERE tpp.purchase_order_line_id = aml.purchase_line_id
                LIMIT 1
            ), {super()._invoiced_category_sql()})
        """
