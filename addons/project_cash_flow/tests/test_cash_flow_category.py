# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from .common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestCashFlowCategory(CashFlowCategoryCase):

    def test_timesheet_is_labor(self):
        employee = self.env["hr.employee"].create({"name": "Worker", "hourly_cost": 50.0})
        self.env["account.analytic.line"].create({
            "name": "Formwork",
            "project_id": self.project.id,
            "task_id": self.task.id,
            "employee_id": employee.id,
            "unit_amount": 2.0,
        })
        self.assertEqual(self._invoiced_by_category(), {"labor": -100.0})

    def test_unlinked_line_is_other(self):
        self.env["account.analytic.line"].create({
            "name": "Misc",
            "account_id": self.analytic_account.id,
            "amount": -30.0,
        })
        self.assertEqual(self._invoiced_by_category(), {"other": -30.0})
