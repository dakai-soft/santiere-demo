# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import date, datetime

from odoo.tests import TransactionCase


class TestEmployeePlanning(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        # Deterministic timezone and working schedule: Monday-Friday,
        # 08:00-16:00 UTC (8 working hours per day).
        cls.company.partner_id.tz = "UTC"
        cls.env.user.tz = "UTC"
        cls.calendar = cls.env["resource.calendar"].create({
            "name": "Site 8h",
            "tz": "UTC",
            "attendance_ids": [
                (0, 0, {
                    "name": "Day %s" % day,
                    "dayofweek": str(day),
                    "hour_from": 8.0,
                    "hour_to": 16.0,
                    "day_period": "morning",
                }) for day in range(5)
            ],
        })
        cls.company.resource_calendar_id = cls.calendar
        cls.project = cls.env["project.project"].create({"name": "Test Project"})
        cls.task = cls.env["project.task"].create({
            "name": "Test Task",
            "project_id": cls.project.id,
        })
        cls.employee = cls.env["hr.employee"].create({
            "name": "Ion Popescu",
            "resource_calendar_id": cls.calendar.id,
        })

    def _create_line(self, **values):
        values = dict({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            # 2026-07-06 is a Monday.
            "planned_date": date(2026, 7, 6),
            "planned_hours": 8.0,
        }, **values)
        return self.env["project.task.employee"].create(values)

    def test_planned_dates_follow_working_schedule(self):
        line = self._create_line()
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 6, 8, 0, 0))
        self.assertEqual(line.planned_date_end, datetime(2026, 7, 6, 16, 0, 0))

    def test_employee_specific_schedule(self):
        # An employee with a part-time schedule (08:00-14:00, 6h/day)
        # spreads the same 8 hours over two days.
        part_time = self.env["resource.calendar"].create({
            "name": "Part Time 6h",
            "tz": "UTC",
            "attendance_ids": [
                (0, 0, {
                    "name": "Day %s" % day,
                    "dayofweek": str(day),
                    "hour_from": 8.0,
                    "hour_to": 14.0,
                    "day_period": "morning",
                }) for day in range(5)
            ],
        })
        self.employee.resource_calendar_id = part_time
        line = self._create_line()
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 6, 8, 0, 0))
        # 6h on Monday, remaining 2h on Tuesday 08:00-10:00.
        self.assertEqual(line.planned_date_end, datetime(2026, 7, 7, 10, 0, 0))

    def test_gantt_drag(self):
        line = self._create_line()
        # Thursday 12:00 -> Friday 12:00: 4h + 4h = 8 working hours.
        line.write({
            "planned_date_start": datetime(2026, 7, 9, 12, 0, 0),
            "planned_date_end": datetime(2026, 7, 10, 12, 0, 0),
        })
        self.assertEqual(line.planned_date, date(2026, 7, 9))
        self.assertEqual(line.planned_hours, 8.0)

    def test_resource_planning_overview(self):
        line = self._create_line(planned_date=date(2026, 7, 7))
        self.env.flush_all()
        row = self.env["construction.resource.planning"].search([
            ("task_id", "=", self.task.id),
            ("resource_type", "=", "employee"),
        ])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.employee_id, self.employee)
        self.assertEqual(row.planned_hours, 8.0)
        self.assertEqual(row.date_start, line.planned_date_start)
        action = row.action_open_source()
        self.assertEqual(action["res_model"], "project.task.employee")
        self.assertEqual(action["res_id"], line.id)
