# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ProjectCashFlowReport(models.Model):
    _inherit = "project.cash.flow.report"

    def _invoiced_category_sql(self):
        """Kilometrii efectivi ai unui transport din task (`syncAnalyticLines`)."""
        return f"""
            CASE
                WHEN EXISTS (SELECT 1 FROM project_task_transport tt
                             WHERE tt.analytic_account_line_id = aal.id)
                    THEN 'transport'
                ELSE {super()._invoiced_category_sql()}
            END
        """
