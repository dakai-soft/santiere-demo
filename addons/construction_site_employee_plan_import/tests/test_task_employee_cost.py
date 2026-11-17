# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.project_cash_flow.tests.common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestTaskEmployeeImportedCost(CashFlowCategoryCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create({"name": "Zidar", "hourly_cost": 40.0})

    def _line(self, **values):
        return self.env["project.task.employee"].create({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "planned_hours": 10.0,
            **values,
        })

    def test_planned_cost_has_company_value(self):
        line = self._line()
        self.assertEqual(line.planned_cost, -400.0)
        self.assertEqual(line.planned_cost_company, -400.0)

    def test_imported_hourly_cost_wins_in_both_currencies(self):
        procurement_line = self.env["project.site.procurement.product"].create({
            "project_id": self.project.id,
            "task_id": self.task.id,
            "to_procure_qty": 1.0,
            "hourly_cost": 55.0,
        })
        line = self._line(procurement_line_id=procurement_line.id)
        self.assertEqual(line.planned_cost, -550.0)
        self.assertEqual(line.planned_cost_company, -550.0)
