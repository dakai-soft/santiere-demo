# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ProjectCashFlowReport(models.Model):
    _inherit = "project.cash.flow.report"

    def _invoiced_category_sql(self):
        """Costul efectiv al unei subcontractări din task (`syncAnalyticLines`)
        sau factura liniei de achiziție generate pentru ea."""
        return f"""
            CASE
                WHEN EXISTS (SELECT 1 FROM project_task_subcontracting ts
                             WHERE ts.analytic_account_line_id = aal.id
                                OR ts.purchase_order_line_id = aml.purchase_line_id)
                    THEN 'subcon'
                ELSE {super()._invoiced_category_sql()}
            END
        """
