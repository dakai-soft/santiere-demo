# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestGuaranteeInPortfolio(TransactionCase):

    def test_active_guarantee_on_site_account(self):
        plan, _other = self.env["account.analytic.plan"]._get_all_plans()
        account = self.env["account.analytic.account"].create({"name": "Șantier (test)", "plan_id": plan.id})
        partner = self.env["res.partner"].create({"name": "Beneficiar (test)"})
        project = self.env["project.project"].create({
            "name": "Șantier (test)", "is_construction_site": True, "account_id": account.id,
            "company_id": self.env.company.id,
        })
        guarantees = self.env["account.guarantee"].create([
            {"partner_id": partner.id, "analytic_account_id": account.id, "state": "active"},
            {"partner_id": partner.id, "analytic_account_id": account.id, "state": "closed"},
        ])
        self.env.flush_all()
        self.env.cr.execute("UPDATE account_guarantee SET balance_company_curr = 500 WHERE id IN %s",
                            (tuple(guarantees.ids),))
        self.env.invalidate_all()
        row = self.env["construction.site.portfolio.report"].search([("project_id", "=", project.id)])
        self.assertEqual(row.guarantee_balance, 500.0, "Doar garanțiile active.")
