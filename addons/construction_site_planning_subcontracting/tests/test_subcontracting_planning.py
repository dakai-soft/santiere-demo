# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import datetime

from odoo.tests import TransactionCase


class TestSubcontractingPlanning(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({"name": "Test Project"})
        cls.task = cls.env["project.task"].create({
            "name": "Test Task",
            "project_id": cls.project.id,
        })
        cls.product = cls.env["product.product"].create({
            "name": "Subcontracted Work",
        })

    def _create_line(self):
        return self.env["project.task.subcontracting"].create({
            "task_id": self.task.id,
            "product_id": self.product.id,
            "planned_qty": 10.0,
            "planned_cost_unit": 100,
            "analytic_account_line_id": 1,
        })

    def test_dates_from_task(self):
        line = self._create_line()
        self.assertFalse(line.planned_date_start)
        self.task.write({
            "planned_date_begin": datetime(2026, 7, 6, 8, 0, 0),
            "date_deadline": datetime(2026, 7, 10, 17, 0, 0),
        })
        self.assertEqual(line.planned_date_start, datetime(2026, 7, 6, 8, 0, 0))
        self.assertEqual(line.planned_date_end, datetime(2026, 7, 10, 17, 0, 0))

    def test_gantt_drag_reschedules_task(self):
        line = self._create_line()
        self.task.write({
            "planned_date_begin": datetime(2026, 7, 6, 8, 0, 0),
            "date_deadline": datetime(2026, 7, 10, 17, 0, 0),
        })
        # Moving the pill in the gantt reschedules the task itself.
        line.write({
            "planned_date_start": datetime(2026, 7, 13, 8, 0, 0),
            "planned_date_end": datetime(2026, 7, 17, 17, 0, 0),
        })
        self.assertEqual(
            self.task.planned_date_begin, datetime(2026, 7, 13, 8, 0, 0)
        )
        self.assertEqual(
            self.task.date_deadline, datetime(2026, 7, 17, 17, 0, 0)
        )

    def test_resource_planning_overview(self):
        line = self._create_line()
        self.task.write({
            "planned_date_begin": datetime(2026, 7, 6, 8, 0, 0),
            "date_deadline": datetime(2026, 7, 10, 17, 0, 0),
        })
        self.env.flush_all()
        row = self.env["construction.resource.planning"].search([
            ("task_id", "=", self.task.id),
            ("resource_type", "=", "subcontracting"),
        ])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.product_id, self.product)
        self.assertEqual(row.date_start, datetime(2026, 7, 6, 8, 0, 0))
        action = row.action_open_source()
        self.assertEqual(action["res_model"], "project.task.subcontracting")
        self.assertEqual(action["res_id"], line.id)
