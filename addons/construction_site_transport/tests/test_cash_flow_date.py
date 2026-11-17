# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import date

from odoo.tests import tagged

from odoo.addons.construction_site.tests.common_cash_flow_date import CashFlowDateCase


@tagged("post_install", "-at_install")
class TestCashFlowDateTransport(CashFlowDateCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "Cash flow"})
        model = cls.env["fleet.vehicle.model"].create({"name": "Basculanta", "brand_id": brand.id})
        cls.vehicle = cls.env["fleet.vehicle"].create(
            {"model_id": model.id, "license_plate": "CF-01-DAT", "sale_km_price": 5.0})

    def _transport(self, **values):
        return self.env["project.task.transport"].create({
            "task_id": self.task.id,
            "transport_id": self.vehicle.id,
            "planned_kms": 20,
            "planned_date": "2027-03-08",
            **values,
        })

    def test_line_follows_planned_date(self):
        transport = self._transport()
        line = transport.budget_line_id
        self.assertEqual((line.date, line.amount), (date(2027, 3, 8), -100.0))
        transport.effective_kms = 15
        self.assertEqual(line.date, date(2027, 3, 8))
        transport.planned_date = "2027-03-15"
        self.assertEqual(line.date, date(2027, 3, 15))
        self.assertEqual(self._transport(planned_date=False).budget_line_id.date, date(2027, 3, 2))

    def test_migration_dates_old_lines(self):
        self._assert_migration_fixes(
            "construction_site_transport/migrations/19.0.0.2.5/end-migration.py",
            self._transport(), date(2027, 3, 8))
