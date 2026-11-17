# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.project_cash_flow.tests.common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestCashFlowCategoryEquipment(CashFlowCategoryCase):

    def test_effective_hours_are_equipment(self):
        equipment = self.env["maintenance.equipment"].create({"name": "Excavator", "cost": 100.0})
        self.env["project.task.equipment"].create({
            "task_id": self.task.id,
            "equipment_id": equipment.id,
            "planned_hours": 8.0,
            "effective_hours": 2.0,
        })
        self.assertEqual(self._invoiced_by_category(), {"equipment": -200.0})

    def test_effective_hours_from_task_form(self):
        """Din formularul de task contextul are `default_project_id`: linia
        analitică nu devine pontaj, deci suma rămâne cea a utilajului."""
        equipment = self.env["maintenance.equipment"].create({"name": "Excavator", "cost": 100.0})
        line = self.env["project.task.equipment"].with_context(
            default_project_id=self.project.id,
        ).create({
            "task_id": self.task.id,
            "equipment_id": equipment.id,
            "effective_hours": 2.0,
        })
        self.assertFalse(line.analytic_account_line_id.project_id)
        self.assertEqual(self._invoiced_by_category(), {"equipment": -200.0})
