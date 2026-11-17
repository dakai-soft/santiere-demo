# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPortfolioReports(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.income = cls.env["account.account"].search([
            ("account_type", "=", "income"),
            ("company_ids", "in", cls.env.company.id),
        ], limit=1)
        root = cls.env["product.category"].create({"name": "Lucrări (test)"})
        cls.parent_categ = cls.env["product.category"].create({"name": "Structură (test)", "parent_id": root.id})
        cls.categ = cls.env["product.category"].create({"name": "Beton (test)", "parent_id": cls.parent_categ.id})
        cls.root_categ = root
        cls.product = cls.env["product.product"].create({
            "name": "Fundație (test)", "type": "service", "categ_id": cls.categ.id,
        })
        cls.partner = cls.env["res.partner"].create({"name": "Client (test)"})
        # Plățile generează notă contabilă (cont de încasări în curs), ca factura să fie
        # reconciliată imediat; altfel Odoo 19 o lasă „in payment” până la extrasul bancar.
        cls.bank = cls.env["account.journal"].search([
            ("type", "=", "bank"), ("company_id", "=", cls.env.company.id)], limit=1)
        outstanding = cls.env["account.account"].create({
            "name": "Încasări în curs (test)", "code": "511999", "account_type": "asset_current",
            "reconcile": True,
        })
        cls.bank.inbound_payment_method_line_ids.payment_account_id = outstanding
        order = cls.env["sale.order"].create({
            "partner_id": cls.partner.id,
            "order_line": [(0, 0, {"product_id": cls.product.id, "price_unit": 2000.0})],
        })
        cls.project = cls.env["project.project"].create({
            "name": "Șantier (test)", "is_construction_site": True, "partner_id": cls.partner.id,
            "company_id": cls.env.company.id,
        })
        cls.task = cls.env["project.task"].create({
            "name": "Fundație", "project_id": cls.project.id, "sale_line_id": order.order_line.id,
        })
        cls.child = cls.env["project.task"].create({
            "name": "Armare", "project_id": cls.project.id, "parent_id": cls.task.id,
        })

    def _set_figures(self, task, **values):
        """Scrie direct cifrele stocate în moneda companiei (costuri negative, ca în model)."""
        columns = ", ".join(f"{name} = %s" for name in values)
        self.env.cr.execute(
            f"UPDATE project_task SET {columns} WHERE id = %s", (*values.values(), task.id))
        self.env.invalidate_all()

    def _portfolio(self):
        return self.env["construction.site.portfolio.report"].search(
            [("project_id", "=", self.project.id)])

    def _invoice(self, amount):
        move = self.env["account.move"].create({
            "move_type": "out_invoice", "partner_id": self.partner.id,
            "invoice_line_ids": [(0, 0, {
                "name": "Situație", "quantity": 1, "price_unit": amount, "tax_ids": [(6, 0, [])],
                "account_id": self.income.id, "task_id": self.task.id,
            })],
        })
        move.action_post()
        return move

    def test_main_tasks_only_and_positive_costs(self):
        """Costul părintelui include deja copilul: nu se adună de două ori."""
        self._set_figures(self.task, planned_revenue_company=2000.0,
                          planned_cost_company=-1000.0, cost_company=-100.0)
        self._set_figures(self.child, planned_revenue_company=800.0,
                          planned_cost_company=-400.0, cost_company=-40.0)
        row = self._portfolio()
        self.assertEqual(len(row), 1)
        self.assertEqual(row.planned_revenue, 2000.0)
        self.assertEqual(row.planned_cost, 1000.0)
        self.assertEqual(row.cost, 100.0)
        self.assertEqual(row.planned_margin, 1000.0)

    def test_cost_ahead_of_progress_is_risk(self):
        if not self.income:
            self.skipTest("Fără cont de venit în planul de conturi.")
        self._set_figures(self.task, planned_revenue_company=2000.0,
                          planned_cost_company=-1000.0, cost_company=-600.0)
        self._invoice(1000.0)
        row = self._portfolio()
        self.assertEqual(row.contract_value, 2000.0)
        self.assertAlmostEqual(row.progress, 0.5)
        self.assertEqual(row.budget_at_progress, 500.0)
        self.assertEqual(row.cost_overrun, 100.0)
        self.assertEqual(row.estimated_cost, 1200.0)
        self.assertEqual(row.forecast_margin, 800.0)
        self.assertEqual(row.risk_level, "2_risk")
        self.assertIn("cost peste buget", row.risk_reason)
        self.assertNotIn("cost peste ritmul planificat", row.risk_reason)

    def test_paid_and_unpaid_from_invoices(self):
        if not self.income:
            self.skipTest("Fără cont de venit în planul de conturi.")
        self._set_figures(self.task, planned_revenue_company=2000.0,
                          planned_cost_company=-1000.0, cost_company=-400.0)
        move = self._invoice(1000.0)
        journal = self.env["account.journal"].search([
            ("type", "=", "bank"), ("company_id", "=", self.env.company.id)], limit=1)
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=move.ids,
        ).create({
            "amount": 400.0, "journal_id": journal.id, "payment_difference_handling": "open",
        })._create_payments()
        row = self._portfolio()
        self.assertEqual(row.invoiced, 1000.0)
        self.assertAlmostEqual(row.paid, 400.0)
        self.assertAlmostEqual(row.unpaid, 600.0)
        self.assertEqual(row.risk_level, "1_warning")
        self.assertIn("încasări întârziate", row.risk_reason)

    def test_project_without_figures_is_on_track(self):
        row = self._portfolio()
        self.assertEqual(row.risk_level, "0_ok")
        self.assertFalse(row.risk_reason)

    def test_product_profitability_by_parent_product(self):
        self._set_figures(self.task, planned_revenue_company=2000.0, revenue_company=500.0,
                          planned_cost_company=-1000.0, cost_company=-300.0)
        self._set_figures(self.child, cost_company=-120.0)
        report = self.env["construction.site.product.profitability.report"]
        self.assertFalse(report.search([("task_id", "=", self.child.id)]),
                         "Sub-task-ul nu are rând propriu: e inclus în task-ul principal.")
        rows = report.search([("task_id", "=", self.task.id)])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.product_id, self.product)
        self.assertEqual(rows.product_categ_id, self.categ)
        self.assertEqual(rows.product_parent_categ_id, self.parent_categ)
        self.assertEqual(rows.product_root_categ_id, self.root_categ)
        self.assertEqual(rows.cost, 300.0)
        self.assertAlmostEqual(rows.progress, 0.25)
        self.assertEqual(rows.margin, 200.0)
        self.assertEqual(rows.forecast_margin, 800.0)

    # ------------------------------------------------------------------
    # Cash și materiale

    def test_cash_report_planned_invoiced_paid(self):
        if not self.income:
            self.skipTest("Fără cont de venit în planul de conturi.")
        self.env["project.cashflow.budget.line"].create({
            "name": "Manoperă", "project_id": self.project.id, "task_id": self.task.id,
            "date": "2026-03-10", "category": "labor", "type": "expense", "amount": -700.0,
        })
        move = self._invoice(1000.0)
        journal = self.env["account.journal"].search([
            ("type", "=", "bank"), ("company_id", "=", self.env.company.id)], limit=1)
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=move.ids,
        ).create({
            "amount": 250.0, "journal_id": journal.id, "payment_difference_handling": "open",
        })._create_payments()
        totals = self.env["construction.site.cash.report"].formatted_read_group(
            [("project_id", "=", self.project.id)], [],
            ["planned_out:sum", "invoiced_in:sum", "paid_in:sum"])[0]
        self.assertEqual(totals["planned_out:sum"], 700.0, "Costul planificat e pozitiv.")
        self.assertEqual(totals["invoiced_in:sum"], 1000.0)
        self.assertAlmostEqual(totals["paid_in:sum"], 250.0)

    def test_material_report_status_and_values(self):
        product = self.env["product.product"].create({"name": "Beton (test)", "type": "consu"})
        line = self.env["project.task.product"].create({
            "task_id": self.task.id, "product_id": product.id, "planned_qty": 10.0,
            "planned_cost_unit": 100.0,
        })
        self.env.flush_all()
        report = self.env["construction.site.material.report"]

        def state(purchase, received, planned_date="2000-01-01"):
            self.env.cr.execute(
                "UPDATE project_task_product SET purchase_qty = %s, received_qty = %s, planned_date = %s,"
                " material_planned_cost_company = -1000 WHERE id = %s",
                (purchase, received, planned_date, line.id))
            self.env.invalidate_all()
            return report.search([("id", "=", line.id)])

        row = state(0.0, 0.0)
        self.assertEqual(row.status, "0_not_ordered")
        self.assertTrue(row.is_late)
        self.assertEqual(row.planned_value, 1000.0)
        self.assertEqual(row.to_order_value, 1000.0)
        row = state(5.0, 0.0)
        self.assertEqual(row.status, "1_partial")
        self.assertEqual(row.to_receive_value, 500.0)
        row = state(10.0, 4.0)
        self.assertEqual(row.status, "2_to_receive")
        self.assertEqual(row.to_receive_value, 600.0)
        row = state(10.0, 10.0, "2999-01-01")
        self.assertEqual(row.status, "3_received")
        self.assertFalse(row.is_late)

    # ------------------------------------------------------------------
    # Starea șantierului

    def test_archived_site_is_closed_without_risk(self):
        self._set_figures(self.task, planned_revenue_company=2000.0,
                          planned_cost_company=-1000.0, cost_company=-1500.0)
        self.assertEqual(self._portfolio().site_state, "execution")
        self.assertTrue(self._portfolio().risk_level)
        self.project.action_archive()
        self.env.invalidate_all()
        row = self.env["construction.site.portfolio.report"].search([("project_id", "=", self.project.id)])
        self.assertEqual(row.site_state, "closed", "Șantierul arhivat rămâne în rapoarte, ca închis.")
        self.assertFalse(row.risk_level, "Riscul se calculează doar pentru șantierele în execuție.")
        Project = self.env["project.project"].with_context(active_test=False)
        self.assertIn(self.project, Project.search([("site_state", "=", "closed")]))
        self.assertNotIn(self.project, Project.search([("site_state", "in", ["execution", "warranty"])]))
