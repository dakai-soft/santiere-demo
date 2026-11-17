# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import date

from odoo.tests import tagged

from odoo.addons.construction_site.tests.common_cash_flow_date import CashFlowDateCase


@tagged("post_install", "-at_install")
class TestCashFlowDateSubcontracting(CashFlowDateCase):
    """Subcontractarea nu are dată proprie: linia urmează sarcina."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.service = cls.env["product.product"].create({"name": "Tencuiala", "type": "service"})

    def _subcontracting(self, task=None):
        return self.env["project.task.subcontracting"].create({
            "task_id": (task or self.task).id,
            "product_id": self.service.id,
            "planned_qty": 2,
            "planned_cost_unit": 300.0,
        })

    def test_line_follows_task(self):
        subcontracting = self._subcontracting()
        line = subcontracting.budget_line_id
        self.assertEqual((line.date, line.amount), (date(2027, 3, 2), -600.0))
        subcontracting.planned_qty = 3
        self.assertEqual((line.date, line.amount), (date(2027, 3, 2), -900.0))
        self.task.write({
            "planned_date_begin": "2027-04-05 10:00:00",
            "date_deadline": "2027-04-20 10:00:00",
        })
        self.assertEqual(line.date, date(2027, 4, 5))
        self.assertEqual(self.manual_line.date, date(2027, 1, 15))

    def test_task_deadline_when_no_start(self):
        task = self._undated_task(date_deadline="2027-06-30 10:00:00")
        self.assertEqual(self._subcontracting(task).budget_line_id.date, date(2027, 6, 30))

    def test_migration_dates_old_lines(self):
        self._assert_migration_fixes(
            "construction_site_subcontracting/migrations/19.0.0.2.7/end-migration.py",
            self._subcontracting(), date(2027, 3, 2))
