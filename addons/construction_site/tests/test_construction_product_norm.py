# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase


class TestConstructionProductNorm(TransactionCase):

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
        cls.pipe = cls.env["product.product"].create({"name": "Teava"})
        cls.general_norm = cls.env["construction.product.norm"].create({
            "product_id": cls.valve.id,
            "time_unit": 10.0,
        })

    def _create_line(self, product, qty):
        return self.env["project.task.product"].create({
            "task_id": self.task.id,
            "product_id": product.id,
            "planned_qty": qty,
        })

    def test_general_norm_applied(self):
        # 40 valves x 10 min = 400 min = 6.67 hours.
        line = self._create_line(self.valve, 40.0)
        self.assertEqual(line.norm_time_unit, 10.0)
        self.assertEqual(line.normed_hours, 6.67)
        self.assertEqual(self.task.material_normed_hours, 6.67)

    def test_product_without_norm(self):
        line = self._create_line(self.pipe, 100.0)
        self.assertEqual(line.norm_time_unit, 0.0)
        self.assertEqual(line.normed_hours, 0.0)

    def test_project_norm_overrides_general(self):
        line = self._create_line(self.valve, 40.0)
        self.assertEqual(line.norm_time_unit, 10.0)
        # A project specific norm overrides the general catalog and the
        # existing material lines are refreshed.
        project_norm = self.env["construction.product.norm"].create({
            "product_id": self.valve.id,
            "project_id": self.project.id,
            "time_unit": 15.0,
        })
        self.assertEqual(line.norm_time_unit, 15.0)
        self.assertEqual(line.normed_hours, 10.0)
        # Removing the override falls back to the general norm.
        project_norm.unlink()
        self.assertEqual(line.norm_time_unit, 10.0)

    def test_norm_update_refreshes_lines(self):
        line = self._create_line(self.valve, 40.0)
        self.general_norm.time_unit = 12.0
        self.assertEqual(line.norm_time_unit, 12.0)
        self.assertEqual(line.normed_hours, 8.0)

    def test_planned_vs_done_normed_hours(self):
        line = self._create_line(self.valve, 40.0)
        # Nothing consumed yet: planned 6:40, done 0:00.
        self.assertEqual(line.normed_hours, 6.67)
        self.assertEqual(line.effective_normed_hours, 0.0)
        self.assertEqual(self.task.material_effective_normed_hours, 0.0)
        # 25 valves consumed on site -> 25 x 10 min = 250 min = 4.17 h.
        line.consumed_qty = 25.0
        self.assertEqual(line.effective_normed_hours, 4.17)
        self.assertEqual(self.task.material_normed_hours, 6.67)
        self.assertEqual(self.task.material_effective_normed_hours, 4.17)

    def test_unique_norm_constraint(self):
        with self.assertRaises(ValidationError):
            self.env["construction.product.norm"].create({
                "product_id": self.valve.id,
                "time_unit": 20.0,
            })
