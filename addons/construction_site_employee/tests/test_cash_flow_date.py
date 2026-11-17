# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import date

from odoo.tests import new_test_user, tagged

from odoo.addons.construction_site.tests.common_cash_flow_date import CashFlowDateCase


@tagged("post_install", "-at_install")
class TestCashFlowDateLabor(CashFlowDateCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create({"name": "Zidar", "hourly_cost": 50.0})

    def _labor(self, **values):
        return self.env["project.task.employee"].create({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "planned_hours": 8,
            "planned_date": "2027-03-06",
            **values,
        })

    def test_line_follows_planned_date(self):
        labor = self._labor()
        line = labor.budget_line_id
        self.assertEqual((line.date, line.amount), (date(2027, 3, 6), -400.0))
        labor.planned_hours = 10
        self.assertEqual((line.date, line.amount), (date(2027, 3, 6), -500.0))
        labor.planned_date = "2027-03-09"
        self.assertEqual(line.date, date(2027, 3, 9))

    def test_undated_line_follows_task(self):
        """Linia cu dată proprie nu se mută cu sarcina; cea fără dată o urmează."""
        dated, undated = self._labor(), self._labor(planned_date=False)
        self.assertEqual(undated.budget_line_id.date, date(2027, 3, 2))
        self.task.write({
            "planned_date_begin": "2027-04-05 10:00:00",
            "date_deadline": "2027-04-20 10:00:00",
        })
        self.assertEqual(dated.budget_line_id.date, date(2027, 3, 6))
        self.assertEqual(undated.budget_line_id.date, date(2027, 4, 5))

    def test_amount_follows_hourly_cost(self):
        labor = self._labor()
        self.employee.hourly_cost = 60.0
        self.assertEqual(labor.budget_line_id.amount, -480.0)

    def test_user_without_cash_flow_rights_deletes_labor(self):
        """Linia de cash flow se creează, se actualizează și se șterge cu
        resursa, fără ca utilizatorul să aibă drepturi pe cash flow."""
        user = new_test_user(self.env, login="cf_labor_user", groups="base.group_user")
        labor = self.env["project.task.employee"].with_user(user).create({
            "task_id": self.task.id, "employee_id": self.employee.id,
            "planned_hours": 8, "planned_date": "2027-03-06",
        })
        line = labor.sudo().budget_line_id
        labor.planned_hours = 9
        self.assertEqual(line.amount, -450.0)
        labor.unlink()
        self.assertFalse(labor.exists())
        self.assertFalse(line.exists())

    def test_migration_dates_old_lines(self):
        self._assert_migration_fixes(
            "construction_site_employee/migrations/19.0.0.2.4/end-migration.py",
            self._labor(), date(2027, 3, 6))
