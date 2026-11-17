# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestProfitabilityReport(TransactionCase):

    def test_missing_cost_module_falls_back_to_zero(self):
        """O coloană de cost a unui modul neinstalat devine 0, nu eroare SQL."""
        Report = self.env["project.task.revenu.report"]
        with patch.object(
            type(Report), "_optional_cost_fields", ("employee_cost", "not_installed_cost"),
        ):
            columns = Report._optional_cost_columns()
        self.assertEqual(columns["not_installed_cost"], "0.0")
        self.assertEqual(
            columns["employee_cost"],
            "t.employee_cost" if "employee_cost" in self.env["project.task"]._fields else "0.0",
        )

    def test_report_query_runs(self):
        Report = self.env["project.task.revenu.report"]
        Report.search([], limit=1)
        Report.formatted_read_group([], [], ["real_profit_company:sum", "real_cost_company:sum"])

    def test_product_and_category_from_contract_line(self):
        """Task-ul și sub-task-ul lui primesc produsul și categoria liniei de contract."""
        parent_categ = self.env["product.category"].create({"name": "Structură (test)"})
        categ = self.env["product.category"].create({"name": "Beton (test)", "parent_id": parent_categ.id})
        product = self.env["product.product"].create({
            "name": "Fundație (test)", "type": "service", "categ_id": categ.id})
        order = self.env["sale.order"].create({
            "partner_id": self.env["res.partner"].create({"name": "Client (test)"}).id,
            "order_line": [(0, 0, {"product_id": product.id, "price_unit": 100.0})],
        })
        project = self.env["project.project"].create({"name": "Șantier (test)", "is_construction_site": True})
        task = self.env["project.task"].create({
            "name": "Fundație", "project_id": project.id, "sale_line_id": order.order_line.id})
        child = self.env["project.task"].create({"name": "Armare", "project_id": project.id, "parent_id": task.id})
        self.env.flush_all()
        Report = self.env["project.task.revenu.report"]
        for record in task | child:
            row = Report.search([("task_id", "=", record.id)])
            self.assertEqual(row.product_id, product)
            self.assertEqual(row.product_categ_id, categ)
            self.assertEqual(row.product_parent_categ_id, parent_categ)
        groups = Report.formatted_read_group(
            [("task_id", "in", (task | child).ids)], ["product_categ_id"], ["__count"])
        self.assertEqual([(g["product_categ_id"][0], g["__count"]) for g in groups], [(categ.id, 2)])
