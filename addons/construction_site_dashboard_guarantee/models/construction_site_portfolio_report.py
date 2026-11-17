# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ConstructionSitePortfolioReport(models.Model):
    _inherit = "construction.site.portfolio.report"

    def _guarantee_join(self):
        """Garanțiile active legate de contul analitic al șantierului.

        `balance_company_curr` e soldul garanției în moneda companiei: suma
        reținută de beneficiar și încă nerestituită, deci de recuperat.
        """
        return """
            LEFT JOIN (
                SELECT gp.id AS project_id,
                       SUM(g.balance_company_curr) AS balance,
                       MIN(g.expiration_date) AS expiration
                FROM account_guarantee g
                JOIN project_project gp ON gp.account_id = g.analytic_account_id
                WHERE g.state = 'active'
                GROUP BY gp.id
            ) guarantee ON guarantee.project_id = p.id
        """
