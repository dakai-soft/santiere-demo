# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase


class TestSubcontractingAnalyticLineUom(TransactionCase):
    """Regression test: the analytic line generated for a subcontracting
    line used to receive a product.template id in product_uom_id, breaking
    the foreign key towards uom_uom on databases where that id did not
    exist as a unit of measure."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plan = cls.env["account.analytic.plan"].create({"name": "Test Plan"})
        cls.analytic_account = cls.env["account.analytic.account"].create({
            "name": "Test Analytic Account",
            "plan_id": cls.plan.id,
        })
        cls.project = cls.env["project.project"].create({
            "name": "Test Project",
            "account_id": cls.analytic_account.id,
        })
        cls.task = cls.env["project.task"].create({
            "name": "Test Task",
            "project_id": cls.project.id,
        })
        cls.product = cls.env["product.product"].create({
            "name": "Subcontracted Work",
        })

    def test_analytic_line_uses_product_uom(self):
        line = self.env["project.task.subcontracting"].create({
            "task_id": self.task.id,
            "product_id": self.product.id,
            "planned_qty": 10.0,
            "planned_cost_unit": 100,
        })
        analytic = line.analytic_account_line_id
        self.assertTrue(analytic, "The analytic line was not created")
        self.assertEqual(
            analytic.product_uom_id,
            self.product.uom_id,
            "The analytic line of a subcontracting must use the product uom",
        )
