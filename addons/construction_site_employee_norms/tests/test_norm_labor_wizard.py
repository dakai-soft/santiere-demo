# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import date

from odoo.exceptions import UserError
from odoo.tests import TransactionCase


class TestNormLaborWizard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({
            "name": "Test Project",
            "is_construction_site": True,
        })
        cls.task = cls.env["project.task"].create({
            "name": "Test Task",
            "project_id": cls.project.id,
        })
        cls.valve = cls.env["product.product"].create({"name": "Robinet"})
        cls.env["construction.product.norm"].create({
            "product_id": cls.valve.id,
            "time_unit": 10.0,
        })
        cls.department = cls.env["hr.department"].create({"name": "Instalatori"})
        # 40 valves x 10 min = 400 min = 6.67 normed hours.
        cls.env["project.task.product"].create({
            "task_id": cls.task.id,
            "product_id": cls.valve.id,
            "planned_qty": 40.0,
        })

    def _make_wizard(self, **values):
        return self.env["project.task.norm.labor.wizard"].create(dict({
            "task_id": self.task.id,
            "hr_department_id": self.department.id,
            "planned_date": date(2026, 7, 6),
        }, **values))

    def test_generate_single_worker(self):
        self.assertEqual(self.task.material_normed_hours, 6.67)
        wizard = self._make_wizard(worker_count=1)
        wizard.action_generate()
        lines = self.task.task_employee_ids
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines.planned_hours, 6.67)
        self.assertEqual(lines.planned_date, date(2026, 7, 6))
        self.assertEqual(lines.hr_department_id, self.department)

    def test_generate_split_workers(self):
        wizard = self._make_wizard(worker_count=2)
        wizard.action_generate()
        lines = self.task.task_employee_ids
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertEqual(line.planned_hours, 3.33)
            self.assertFalse(line.employee_id)

    def test_no_normed_hours(self):
        task = self.env["project.task"].create({
            "name": "Empty Task",
            "project_id": self.project.id,
        })
        wizard = self._make_wizard(task_id=task.id)
        with self.assertRaises(UserError):
            wizard.action_generate()
