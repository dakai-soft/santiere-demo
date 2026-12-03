# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSubcontractingReportCategory(TransactionCase):
    """The subcontracting report shows the product category and its parent, read from the
    product at each query: a category set later shows at once."""

    def test_category_and_parent(self):
        parent = self.env["product.category"].create({"name": "Lucrări (test)"})
        categ = self.env["product.category"].create({"name": "Zidărie (test)", "parent_id": parent.id})
        product = self.env["product.product"].create({"name": "Masonry (test)", "type": "service"})
        project = self.env["project.project"].create({"name": "Site (test)"})
        task = self.env["project.task"].create({"name": "Walls", "project_id": project.id})
        line = self.env["project.task.subcontracting"].create({
            "task_id": task.id, "product_id": product.id, "planned_qty": 1.0, "planned_cost_unit": 300.0,
        })
        Report = self.env["project.task.subcontracting.report"]
        row = Report.search([("id", "=", line.id)])
        self.assertEqual(row.product_id, product)
        self.assertFalse(row.product_categ_id)
        product.categ_id = categ
        self.env.invalidate_all()
        row = Report.search([("id", "=", line.id)])
        self.assertEqual(row.product_categ_id, categ)
        self.assertEqual(row.product_parent_categ_id, parent)
        groups = Report.formatted_read_group(
            [("task_id", "=", task.id)], ["product_parent_categ_id"], ["__count"])
        self.assertEqual(groups[0]["product_parent_categ_id"][0], parent.id)

    def test_subcontractor_in_the_profitability_report(self):
        """The subcontracting line shows its subcontractor (the partner of its purchase order)
        in Project Profitability and in the subcontracting report."""
        categ = self.env["product.category"].create({"name": "Instalații (test)"})
        product = self.env["product.product"].create(
            {"name": "Instalație sanitară (test)", "type": "service", "categ_id": categ.id})
        subcontractor = self.env["res.partner"].create({"name": "Subcontractor SRL (test)"})
        project = self.env["project.project"].create({"name": "Site (test)", "is_construction_site": True})
        task = self.env["project.task"].create({"name": "Plumbing", "project_id": project.id})
        line = self.env["project.task.subcontracting"].create({
            "task_id": task.id, "product_id": product.id, "planned_qty": 1.0, "planned_cost_unit": 800.0,
        })
        order = self.env["purchase.order"].create({
            "partner_id": subcontractor.id,
            "order_line": [(0, 0, {"product_id": product.id, "product_qty": 1, "price_unit": 750.0})],
        })
        line.purchase_order_line_id = order.order_line
        self.env.flush_all()
        row = self.env["project.task.cost.product.report"].search(
            [("task_id", "=", task.id), ("cost_type", "=", "subcontracting")])
        self.assertEqual((row.vendor_id, row.product_id, row.product_categ_id), (subcontractor, product, categ))
        self.assertEqual(row.planned_cost, 800.0)
        report = self.env["project.task.subcontracting.report"].search([("id", "=", line.id)])
        self.assertEqual(report.vendor_id, subcontractor)
