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
        # Deterministic timezone so 08:00 local == 08:00 UTC in assertions.
        cls.company.partner_id.tz = "UTC"
        cls.env.user.tz = "UTC"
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
            "planned_date": date(2026, 7, 6),
            "planned_hours": 16.0,
            "analytic_account_line_id": 1,
        }, **values)
        return self.env["project.task.equipment"].create(values)

    def test_planned_dates(self):
        line = self._create_line()
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 6, 8, 0, 0))
        self.assertEqual(
            line.planned_date_end - line.planned_date_start,
            timedelta(hours=16),
        )

    def test_zero_hours_placeholder(self):
        line = self._create_line(planned_hours=0.0)
        # Lines without allocated hours still get a 1 hour pill.
        self.assertEqual(
            line.planned_date_end - line.planned_date_start,
            timedelta(hours=1),
        )

    def test_gantt_drag(self):
        line = self._create_line()
        # Simulate a drag & drop: the gantt writes both dates, keeping the
        # duration.
        line.write({
            "planned_date_start": datetime(2026, 7, 9, 12, 0, 0),
            "planned_date_end": datetime(2026, 7, 10, 4, 0, 0),
        })
        self.assertEqual(line.planned_date, date(2026, 7, 9))
        self.assertEqual(line.planned_hours, 16.0)

    def test_gantt_resize(self):
        line = self._create_line()
        # Simulate a pill resize: the gantt only writes the stop date.
        line.write({
            "planned_date_end": line.planned_date_start + timedelta(hours=24),
        })
        self.assertEqual(line.planned_hours, 24.0)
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
