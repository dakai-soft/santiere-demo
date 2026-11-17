# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestTimesheetBudgetLine(TransactionCase):
    """Linia de angajat creată din pontaj nu are linie de cash flow."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create({"name": "Worker", "hourly_cost": 50.0})
        cls.project = cls.env["project.project"].create({"name": "Site"})
        cls.task = cls.env["project.task"].create({"name": "Masonry", "project_id": cls.project.id})
        cls.planned = cls.env["project.task.employee"].create({
            "task_id": cls.task.id,
            "employee_id": cls.employee.id,
            "planned_hours": 10.0,
        })

    def _timesheet(self):
        return self.env["account.analytic.line"].create({
            "name": "Work",
            "project_id": self.project.id,
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "unit_amount": 2.0,
            "date": "2026-10-30",
        })

    def test_planned_line_has_budget_line(self):
        self.assertEqual(self.planned.budget_line_id.amount, -500.0)

    def test_timesheet_line_has_no_budget_line(self):
        self._timesheet()
        unplanned = self.task.task_employee_ids - self.planned
        self.assertTrue(unplanned)
        self.assertFalse(unplanned.budget_line_id)
        self.assertEqual(
            self.env["project.cashflow.budget.line"].search([("task_id", "=", self.task.id)]),
            self.planned.budget_line_id,
        )

    def test_planning_the_timesheet_line_adds_budget_line(self):
        self._timesheet()
        unplanned = self.task.task_employee_ids - self.planned
        unplanned.planned_hours = 4.0
        self.assertEqual(unplanned.budget_line_id.amount, -200.0)
