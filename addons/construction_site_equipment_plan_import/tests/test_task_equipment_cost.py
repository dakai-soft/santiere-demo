# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.project_cash_flow.tests.common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestTaskEquipmentImportedCost(CashFlowCategoryCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.equipment = cls.env["maintenance.equipment"].create({"name": "Excavator", "cost": 100.0})

    def _line(self, **values):
        return self.env["project.task.equipment"].create({
            "task_id": self.task.id,
            "equipment_id": self.equipment.id,
            "planned_hours": 10.0,
            "effective_hours": 2.0,
            **values,
        })

    def _procurement_line(self, hourly_cost):
        return self.env["project.site.procurement.product"].create({
            "project_id": self.project.id,
            "task_id": self.task.id,
            "to_procure_qty": 1.0,
            "e_hourly_cost": hourly_cost,
        })

    def test_equipment_cost_has_company_value(self):
        line = self._line()
        self.assertEqual(line.hour_cost, 100.0)
        self.assertEqual(line.hour_cost_company, 100.0)
        self.assertEqual(line.effective_cost_company, -200.0)

    def test_imported_hourly_cost_wins_in_both_currencies(self):
        line = self._line(procurement_line_id=self._procurement_line(150.0).id)
        self.assertEqual(line.hour_cost, 150.0)
        self.assertEqual(line.hour_cost_company, 150.0)
        self.assertEqual(line.planned_cost_company, -1500.0)

    def test_unit_cost_override_wins_over_import(self):
        line = self._line(
            procurement_line_id=self._procurement_line(150.0).id,
            unit_cost_override=80.0,
        )
        self.assertEqual(line.hour_cost, 80.0)
        self.assertEqual(line.hour_cost_company, 80.0)
