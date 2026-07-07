# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import date, datetime, timedelta

from odoo.tests import TransactionCase


class TestEmployeePlanning(TransactionCase):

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
        cls.employee = cls.env["hr.employee"].create({
            "name": "Ion Popescu",
        })

    def test_planned_dates(self):
        line = self.env["project.task.employee"].create({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "planned_date": date(2026, 7, 6),
            "planned_hours": 8.0,
        })
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 6, 8, 0, 0))
        self.assertEqual(
            line.planned_date_end - line.planned_date_start,
            timedelta(hours=8),
        )

    def test_gantt_drag(self):
        line = self.env["project.task.employee"].create({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "planned_date": date(2026, 7, 6),
            "planned_hours": 8.0,
        })
        line.write({
            "planned_date_start": datetime(2026, 7, 9, 12, 0, 0),
            "planned_date_end": datetime(2026, 7, 9, 20, 0, 0),
        })
        self.assertEqual(line.planned_date, date(2026, 7, 9))
        self.assertEqual(line.planned_hours, 8.0)

    def test_resource_planning_overview(self):
        line = self.env["project.task.employee"].create({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "planned_date": date(2026, 7, 7),
            "planned_hours": 8.0,
        })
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
