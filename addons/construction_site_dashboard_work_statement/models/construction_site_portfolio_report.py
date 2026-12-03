# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ConstructionSitePortfolioReport(models.Model):
    _inherit = "construction.site.portfolio.report"

    def _progress_join(self):
        """Contracted (confirmed estimates) and executed (work statements)
        per project, in company currency, from the progressive billing report."""
        billing = self.env["construction.site.billing.report"]._table_query
        return f"""
            LEFT JOIN (
                SELECT billing.project_id,
                       SUM(billing.deviz_contracted_company) AS contracted,
                       SUM(billing.executed_cumulated_company) AS executed
                FROM ({billing}) billing
                GROUP BY billing.project_id
            ) progress ON progress.project_id = p.id
        """


class ConstructionSiteProductProfitabilityReport(models.Model):
    _inherit = "construction.site.product.profitability.report"

    def _progress_join(self):
        """Contracted and executed per main task (sub-tasks included),
        in company currency, from the progressive billing report."""
        billing = self.env["construction.site.billing.report"]._table_query
        return f"""
            LEFT JOIN (
                SELECT tree.root_id AS task_id,
                       SUM(billing.deviz_contracted_company) AS contracted,
                       SUM(billing.executed_cumulated_company) AS executed
                FROM ({billing}) billing
                JOIN tree ON tree.task_id = billing.task_id
                GROUP BY tree.root_id
            ) progress ON progress.task_id = r.id
        """
