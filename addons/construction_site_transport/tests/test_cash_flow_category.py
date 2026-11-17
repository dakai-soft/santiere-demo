# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.project_cash_flow.tests.common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestCashFlowCategoryTransport(CashFlowCategoryCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "Brand"})
        model = cls.env["fleet.vehicle.model"].create({"name": "Truck", "brand_id": brand.id})
        cls.vehicle = cls.env["fleet.vehicle"].create({"model_id": model.id, "sale_km_price": 2.0})

    def test_effective_kms_are_transport(self):
        self.env["project.task.transport"].create({
            "task_id": self.task.id,
            "transport_id": self.vehicle.id,
            "planned_kms": 100.0,
            "effective_kms": 30.0,
        })
        self.assertEqual(self._invoiced_by_category(), {"transport": -60.0})

    def test_effective_kms_from_task_form(self):
        """Din formularul de task contextul are `default_project_id`: linia
        analitică nu devine pontaj, deci suma rămâne cea a transportului."""
        line = self.env["project.task.transport"].with_context(
            default_project_id=self.project.id,
        ).create({
            "task_id": self.task.id,
            "transport_id": self.vehicle.id,
            "effective_kms": 30.0,
        })
        self.assertFalse(line.analytic_account_line_id.project_id)
        self.assertEqual(self._invoiced_by_category(), {"transport": -60.0})
