# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase


class TestTransportAnalyticLineUom(TransactionCase):
    """Regression test: the analytic line generated for a transport line
    used to receive a product.template id in product_uom_id, breaking the
    foreign key towards uom_uom on databases where that id did not exist
    as a unit of measure."""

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
        cls.vehicle_brand = cls.env["fleet.vehicle.model.brand"].create(
            {"name": "Test Brand"}
        )
        cls.vehicle_model = cls.env["fleet.vehicle.model"].create({
            "name": "Test Vehicle Model",
            "brand_id": cls.vehicle_brand.id,
        })
        cls.vehicle = cls.env["fleet.vehicle"].create({
            "name": "Test Vehicle",
            "model_id": cls.vehicle_model.id,
            "sale_km_price": 2.5,
        })

    def test_analytic_line_uses_km_uom(self):
        line = self.env["project.task.transport"].create({
            "task_id": self.task.id,
            "transport_id": self.vehicle.id,
            "planned_kms": 100.0,
            "effective_kms": 60.0,
        })
        analytic = line.analytic_account_line_id
        self.assertTrue(analytic, "The analytic line was not created")
        self.assertEqual(
            analytic.product_uom_id,
            self.env.ref("uom.product_uom_km"),
            "The analytic line of a transport must be measured in km",
        )
