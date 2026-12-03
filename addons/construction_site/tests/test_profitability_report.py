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


@tagged("post_install", "-at_install")
class TestCostProductReport(TransactionCase):
    """Costs classified by the products used in the tasks, with the category and its parent."""

    def test_material_planned_and_actual_by_product(self):
        parent = self.env["product.category"].create({"name": "Structure (test)"})
        categ = self.env["product.category"].create({"name": "Concrete (test)", "parent_id": parent.id})
        product = self.env["product.product"].create({
            "name": "Concrete C25 (test)", "type": "consu", "categ_id": categ.id, "standard_price": 100.0,
        })
        project = self.env["project.project"].create({"name": "Site (test)", "is_construction_site": True})
        task = self.env["project.task"].create({"name": "Foundation", "project_id": project.id})
        line = self.env["project.task.product"].create({
            "task_id": task.id, "product_id": product.id, "planned_qty": 10.0,
        })
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE project_task_product SET material_cost_company = -1200, received_qty = 12 WHERE id = %s",
            (line.id,))
        self.env.invalidate_all()
        row = self.env["project.task.cost.product.report"].search(
            [("task_id", "=", task.id), ("cost_type", "=", "material")])
        self.assertEqual(row.product_id, product)
        self.assertEqual(row.product_categ_id, categ)
        self.assertEqual(row.product_parent_categ_id, parent)
        self.assertEqual((row.planned_qty, row.effective_qty), (10.0, 12.0))
        self.assertAlmostEqual(row.planned_cost, -line.material_planned_cost_company)
        self.assertEqual(row.effective_cost, 1200.0)
        self.assertAlmostEqual(row.variance, 1200.0 - row.planned_cost)
        groups = self.env["project.task.cost.product.report"].formatted_read_group(
            [("project_id", "=", project.id)], ["product_parent_categ_id"], ["effective_cost:sum"])
        self.assertEqual(groups[0]["product_parent_categ_id"][0], parent.id)

    def test_every_cost_type_is_in_the_report(self):
        """Each installed resource module adds its lines; the query runs with all of them."""
        Report = self.env["project.task.cost.product.report"]
        Report.formatted_read_group([], ["cost_type"], ["planned_cost:sum", "effective_cost:sum"])
        expected = {"material"} | {
            cost_type for cost_type, model in (
                ("employee", "project.task.employee"), ("equipment", "project.task.equipment"),
                ("transport", "project.task.transport"), ("subcontracting", "project.task.subcontracting"),
            ) if model in self.env
        }
        # materials and the resources, plus the two parts of the other costs (bills, planned)
        self.assertEqual(len(Report._cost_parts()), len(expected) + 2)

    def _material(self, task, product, planned, actual=0.0):
        line = self.env["project.task.product"].create({
            "task_id": task.id, "product_id": product.id, "planned_qty": 1.0,
        })
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE project_task_product SET material_planned_cost_company = %s, material_cost_company = %s"
            " WHERE id = %s", (-planned, -actual, line.id))
        return line

    def test_revenue_split_by_planned_cost(self):
        """The revenue of the main task goes to the cost lines of its tree, by planned cost."""
        concrete, steel = self.env["product.product"].create([
            {"name": "Concrete (test)", "type": "consu"}, {"name": "Steel (test)", "type": "consu"}])
        project = self.env["project.project"].create({"name": "Site (test)", "is_construction_site": True})
        main = self.env["project.task"].create({"name": "Structure", "project_id": project.id})
        child = self.env["project.task"].create({"name": "Slab", "project_id": project.id, "parent_id": main.id})
        empty = self.env["project.task"].create({"name": "Design", "project_id": project.id})
        self._material(main, concrete, 300.0, 400.0)
        self._material(child, steel, 100.0, 50.0)
        self.env.cr.execute(
            "UPDATE project_task SET planned_revenue_company = 1000, revenue_company = 600 WHERE id = %s",
            (main.id,))
        self.env.cr.execute(
            "UPDATE project_task SET planned_revenue_company = 200, revenue_company = 0 WHERE id = %s",
            (empty.id,))
        self.env.invalidate_all()
        Report = self.env["project.task.cost.product.report"]
        rows = {r.product_id: r for r in Report.search([("root_task_id", "=", main.id)])}
        self.assertEqual(rows[concrete].planned_revenue, 750.0)
        self.assertEqual(rows[steel].planned_revenue, 250.0, "The subtask line takes its share.")
        self.assertEqual(rows[concrete].revenue, 450.0)
        self.assertEqual(rows[concrete].margin, 50.0)
        self.assertEqual(rows[steel].planned_margin, 150.0)
        none = Report.search([("root_task_id", "=", empty.id)])
        self.assertEqual((none.cost_type, none.planned_revenue), ("none", 200.0),
                         "A main task without planned cost keeps its revenue.")
        totals = Report.formatted_read_group(
            [("project_id", "=", project.id)], [], ["planned_revenue:sum", "revenue:sum"])[0]
        self.assertEqual((totals["planned_revenue:sum"], totals["revenue:sum"]), (1200.0, 600.0))

    def test_category_kept_when_the_product_moves(self):
        """The report keeps the category the product had on the line: moving the product to
        another category changes only the lines created after."""
        old, new = self.env["product.category"].create([{"name": "Old (test)"}, {"name": "New (test)"}])
        product = self.env["product.product"].create({"name": "Brick (test)", "type": "consu", "categ_id": old.id})
        project = self.env["project.project"].create({"name": "Site (test)", "is_construction_site": True})
        task = self.env["project.task"].create({"name": "Walls", "project_id": project.id})
        first = self._material(task, product, 100.0)
        product.categ_id = new
        second = self._material(task, product, 50.0)
        self.assertEqual((first.product_categ_id, second.product_categ_id), (old, new))
        self.env.invalidate_all()
        Report = self.env["project.task.cost.product.report"]
        groups = {g["product_categ_id"][0]: g["planned_cost:sum"] for g in Report.formatted_read_group(
            [("task_id", "=", task.id)], ["product_categ_id"], ["planned_cost:sum"])}
        self.assertEqual(groups, {old.id: 100.0, new.id: 50.0})

    def test_other_costs_from_vendor_bills(self):
        """Vendor bill lines on the task for a product that is not a resource line are other
        costs, with the category of their product; the planned extra cost too."""
        categ = self.env["product.category"].create({"name": "Utilities (test)"})
        power = self.env["product.product"].create({"name": "Power (test)", "type": "service", "categ_id": categ.id})
        concrete = self.env["product.product"].create({"name": "Concrete (test)", "type": "consu"})
        project = self.env["project.project"].create({"name": "Site (test)", "is_construction_site": True})
        task = self.env["project.task"].create({
            "name": "Site works", "project_id": project.id, "planned_extra_cost": 300.0})
        self._material(task, concrete, 1000.0)
        expense = self.env["account.account"].search([
            ("account_type", "=", "expense"), ("company_ids", "in", self.env.company.id)], limit=1)
        bill = self.env["account.move"].create({
            "move_type": "in_invoice", "partner_id": self.env["res.partner"].create({"name": "Utility"}).id,
            "invoice_date": "2026-11-01",
            "invoice_line_ids": [
                (0, 0, {"product_id": power.id, "quantity": 1, "price_unit": 500.0, "tax_ids": [(6, 0, [])],
                        "account_id": expense.id, "task_id": task.id}),
                (0, 0, {"product_id": concrete.id, "quantity": 1, "price_unit": 900.0, "tax_ids": [(6, 0, [])],
                        "account_id": expense.id, "task_id": task.id}),
            ],
        })
        bill.action_post()
        self.env.invalidate_all()
        other = self.env["project.task.cost.product.report"].search(
            [("task_id", "=", task.id), ("cost_type", "=", "other")])
        billed = other.filtered("product_id")
        self.assertEqual(billed.product_id, power, "The concrete bill is the material's, not another cost.")
        self.assertEqual((billed.effective_cost, billed.product_categ_id), (500.0, categ))
        self.assertAlmostEqual(sum(other.mapped("planned_cost")), task.planned_extra_cost_company)

    def test_site_without_company_has_a_currency(self):
        """A site without company is valued in the current company's currency: the report
        shows the amounts with it, in both profitability reports."""
        product = self.env["product.product"].create({"name": "Sand (test)", "type": "consu"})
        project = self.env["project.project"].create(
            {"name": "Shared site (test)", "is_construction_site": True, "company_id": False})
        task = self.env["project.task"].create({"name": "Earthworks", "project_id": project.id})
        self._material(task, product, 100.0)
        self.env.invalidate_all()
        currency = self.env.company.currency_id
        rows = self.env["project.task.cost.product.report"].search([("task_id", "=", task.id)])
        self.assertEqual(rows.currency_id, currency)
        per_task = self.env["project.task.revenu.report"].search([("task_id", "=", task.id)])
        self.assertEqual(per_task.company_currency_id, currency)
