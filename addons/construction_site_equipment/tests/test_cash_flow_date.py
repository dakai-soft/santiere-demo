# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import date

from odoo.tests import tagged

from odoo.addons.construction_site.tests.common_cash_flow_date import CashFlowDateCase


@tagged("post_install", "-at_install")
class TestCashFlowDateEquipment(CashFlowDateCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.equipment = cls.env["maintenance.equipment"].create({"name": "Excavator", "cost": 100.0})

    def _equipment(self, **values):
        return self.env["project.task.equipment"].create({
            "task_id": self.task.id,
            "equipment_id": self.equipment.id,
            "planned_hours": 4,
            "planned_date": "2027-03-07",
            **values,
        })

    def test_line_follows_planned_date(self):
        equipment = self._equipment()
        line = equipment.budget_line_id
        self.assertEqual((line.date, line.amount), (date(2027, 3, 7), -400.0))
        equipment.effective_hours = 2
        self.assertEqual(line.date, date(2027, 3, 7))
        equipment.planned_date = "2027-03-12"
        self.assertEqual(line.date, date(2027, 3, 12))
        self.assertEqual(self._equipment(planned_date=False).budget_line_id.date, date(2027, 3, 2))

    def test_migration_dates_old_lines(self):
        self._assert_migration_fixes(
            "construction_site_equipment/migrations/19.0.0.2.5/end-migration.py",
            self._equipment(), date(2027, 3, 7))
