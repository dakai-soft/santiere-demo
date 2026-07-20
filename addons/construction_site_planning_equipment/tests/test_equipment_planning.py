# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import date, datetime, timedelta

from odoo.tests import TransactionCase


class TestEquipmentPlanning(TransactionCase):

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
        cls.equipment = cls.env["maintenance.equipment"].create({
            "name": "Excavator",
        })

    def _create_line(self, **values):
        values = dict({
            "task_id": self.task.id,
            "equipment_id": self.equipment.id,
            # 2026-07-06 is a Monday.
            "planned_date": date(2026, 7, 6),
            "planned_hours": 16.0,
            "analytic_account_line_id": 1,
        }, **values)
        return self.env["project.task.equipment"].create(values)

    def test_planned_dates_follow_working_schedule(self):
        line = self._create_line()
        # Start: first working moment of the planned date.
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 6, 8, 0, 0))
        # 16 working hours at 8h/day: Monday 08-16 + Tuesday 08-16.
        self.assertEqual(line.planned_date_end, datetime(2026, 7, 7, 16, 0, 0))

    def test_weekend_is_skipped(self):
        # 2026-07-11 is a Saturday: the line starts the next Monday.
        line = self._create_line(planned_date=date(2026, 7, 11), planned_hours=8.0)
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 13, 8, 0, 0))
        self.assertEqual(line.planned_date_end, datetime(2026, 7, 13, 16, 0, 0))

    def test_zero_hours_placeholder(self):
        line = self._create_line(planned_hours=0.0)
        # Lines without allocated hours still get a 1 hour pill.
        self.assertEqual(
            line.planned_date_end - line.planned_date_start,
            timedelta(hours=1),
        )

    def test_gantt_drag(self):
        line = self._create_line()
        # Simulate a drag & drop: Thursday 12:00 -> Friday 12:00. The
        # allocated hours are the WORKING hours of the new window:
        # Thursday 12-16 (4h) + Friday 08-12 (4h) = 8h.
        line.write({
            "planned_date_start": datetime(2026, 7, 9, 12, 0, 0),
            "planned_date_end": datetime(2026, 7, 10, 12, 0, 0),
        })
        self.assertEqual(line.planned_date, date(2026, 7, 9))
        self.assertEqual(line.planned_hours, 8.0)

    def test_gantt_resize(self):
        line = self._create_line()
        # Resize the pill from Monday 08:00 to Wednesday 12:00:
        # 8h + 8h + 4h = 20 working hours.
        line.write({
            "planned_date_end": datetime(2026, 7, 8, 12, 0, 0),
        })
        self.assertEqual(line.planned_hours, 20.0)
        self.assertEqual(line.planned_date, date(2026, 7, 6))

    def test_resource_planning_overview(self):
        line = self._create_line()
        self.env.flush_all()
        row = self.env["construction.resource.planning"].search([
            ("task_id", "=", self.task.id),
            ("resource_type", "=", "equipment"),
        ])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.equipment_id, self.equipment)
        self.assertEqual(row.planned_hours, 16.0)
        self.assertEqual(row.date_start, line.planned_date_start)
        # The overview row opens the resource line behind it.
        action = row.action_open_source()
        self.assertEqual(action["res_model"], "project.task.equipment")
        self.assertEqual(action["res_id"], line.id)

    def test_fallback_without_calendar(self):
        # Without any working schedule the line falls back to the legacy
        # behaviour: planned date at 08:00 + allocated hours in clock time.
        self.company.resource_calendar_id = False
        line = self._create_line()
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 6, 8, 0, 0))
        self.assertEqual(
            line.planned_date_end - line.planned_date_start,
            timedelta(hours=16),
        )

    def test_gantt_drag_to_weekend(self):
        line = self._create_line()
        # Dragging the pill entirely on a weekend: no working hours in the
        # window, so the allocated hours are KEPT and the recompute lays
        # the line out from the next working day.
        line.write({
            "planned_date_start": datetime(2026, 7, 11, 8, 0, 0),
            "planned_date_end": datetime(2026, 7, 11, 12, 0, 0),
        })
        self.assertEqual(line.planned_hours, 16.0)
        self.assertEqual(line.planned_date, date(2026, 7, 11))
        # 2026-07-11 is a Saturday: the pill lands on Monday and spreads
        # the 16 hours over two working days.
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 13, 8, 0, 0))
        self.assertEqual(line.planned_date_end, datetime(2026, 7, 14, 16, 0, 0))
