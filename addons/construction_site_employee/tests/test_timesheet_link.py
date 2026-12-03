# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestTimesheetLink(TransactionCase):
    """Pontajul se leagă la creare de planificarea din aceeași lună."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create({"name": "Worker", "hourly_cost": 50.0})
        cls.project = cls.env["project.project"].create({"name": "Site"})
        cls.task = cls.env["project.task"].create({"name": "Masonry", "project_id": cls.project.id})
        cls.Line = cls.env["project.task.employee"]

    def _plan(self, date):
        return self.Line.create({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "planned_hours": 8.0,
            "planned_date": date,
        })

    def _timesheet(self, date, hours=2.0):
        return self.env["account.analytic.line"].create({
            "name": "Work",
            "project_id": self.project.id,
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "unit_amount": hours,
            "date": date,
        })

    def test_closest_planning_before_in_month(self):
        self._plan("2026-11-02")
        line = self._plan("2026-11-10")
        self._plan("2026-11-20")
        timesheet = self._timesheet("2026-11-15")
        self.assertEqual(timesheet.task_employee_id, line)
        self.assertEqual(line.effective_hours, 2)
        self.assertEqual(len(self.task.task_employee_ids), 3)

    def test_only_later_planning_in_month(self):
        line = self._plan("2026-11-20")
        self.assertEqual(self._timesheet("2026-11-05").task_employee_id, line)

    def test_other_month_creates_line(self):
        self._plan("2026-10-30")
        timesheet = self._timesheet("2026-11-05")
        self.assertEqual(timesheet.task_employee_id.planned_date.isoformat(), "2026-11-05")
        self.assertEqual(len(self.task.task_employee_ids), 2)

    def test_new_planning_does_not_move_timesheet(self):
        first = self._plan("2026-11-02")
        timesheet = self._timesheet("2026-11-15")
        later = self._plan("2026-11-12")
        self.assertEqual(timesheet.task_employee_id, first)
        self.assertEqual(first.effective_hours, 2)
        self.assertEqual(later.effective_hours, 0)

    def test_department_when_employee_not_planned(self):
        department = self.env["hr.department"].create({"name": "Masons"})
        self.employee.department_id = department
        line = self.Line.create({
            "task_id": self.task.id,
            "hr_department_id": department.id,
            "planned_hours": 16.0,
            "planned_date": "2026-11-03",
        })
        timesheet = self._timesheet("2026-11-05")
        self.assertEqual(timesheet.task_employee_id, line)
        self.assertEqual(line.effective_hours, 2)

    def test_employee_before_department(self):
        department = self.env["hr.department"].create({"name": "Masons"})
        self.employee.department_id = department
        self.Line.create({
            "task_id": self.task.id,
            "hr_department_id": department.id,
            "planned_hours": 16.0,
            "planned_date": "2026-11-04",
        })
        line = self._plan("2026-11-02")
        self.assertEqual(self._timesheet("2026-11-05").task_employee_id, line)
