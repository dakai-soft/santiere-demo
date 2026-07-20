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

    def test_get_norm_times_batch(self):
        # Pricelist-like resolution, whatever the source of the norm.
        self.env["construction.product.norm"].create({
            "product_id": self.pipe.id,
            "time_unit": 2.0,
        })
        self.env["construction.product.norm"].create({
            "product_id": self.valve.id,
            "project_id": self.project.id,
            "time_unit": 15.0,
        })
        products = self.valve | self.pipe
        norm_model = self.env["construction.product.norm"]
        # Without a project: the general catalog applies.
        self.assertEqual(
            norm_model.get_norm_times(products),
            {self.valve.id: 10.0, self.pipe.id: 2.0},
        )
        # With the project: its override replaces the general norm, the
        # rest keeps following the general catalog.
        self.assertEqual(
            norm_model.get_norm_times(products, self.project),
            {self.valve.id: 15.0, self.pipe.id: 2.0},
        )
        self.assertEqual(norm_model.get_norm_time(self.valve, self.project), 15.0)
        # Deprecated alias keeps working.
        self.assertEqual(norm_model._get_norm_minutes(self.valve, self.project), 15.0)

    def test_applicable_norms_smart_button(self):
        self.env["construction.product.norm"].create({
            "product_id": self.pipe.id,
            "time_unit": 2.0,
        })
        project_norm = self.env["construction.product.norm"].create({
            "product_id": self.valve.id,
            "project_id": self.project.id,
            "time_unit": 15.0,
        })
        norm_model = self.env["construction.product.norm"]
        applicable = norm_model._get_applicable_norms(self.project)
        # One norm per product: the valve override + the general pipe norm;
        # the overridden general valve norm is excluded.
        self.assertEqual(len(applicable), 2)
        self.assertIn(project_norm, applicable)
        self.assertNotIn(self.general_norm, applicable)
        self.assertEqual(
            applicable.filtered(lambda n: not n.project_id).product_id, self.pipe
        )
        self.assertEqual(self.project.applicable_norm_count, 2)
        action = self.project.action_view_applicable_norms()
        self.assertEqual(sorted(action["domain"][0][2]), sorted(applicable.ids))

    def test_norm_scope(self):
        self.assertEqual(self.general_norm.norm_scope, "general")
        project_norm = self.env["construction.product.norm"].create({
            "product_id": self.pipe.id,
            "project_id": self.project.id,
            "time_unit": 5.0,
        })
        self.assertEqual(project_norm.norm_scope, "project")

    def test_compute_norm_time_unit_batch_multi_project(self):
        # The material lines compute resolves the norms per project, in
        # batch: same product, different projects, different norms.
        other_project = self.env["project.project"].create({
            "name": "Other Project",
            "is_construction_site": True,
        })
        other_task = self.env["project.task"].create({
            "name": "Other Task",
            "project_id": other_project.id,
        })
        self.env["construction.product.norm"].create({
            "product_id": self.valve.id,
            "project_id": other_project.id,
            "time_unit": 20.0,
        })
        line_general = self._create_line(self.valve, 10.0)
        line_override = self.env["project.task.product"].create({
            "task_id": other_task.id,
            "product_id": self.valve.id,
            "planned_qty": 10.0,
        })
        # First project has no override -> general norm (10 min); the
        # other project uses its own catalog (20 min).
        self.assertEqual(line_general.norm_time_unit, 10.0)
        self.assertEqual(line_override.norm_time_unit, 20.0)

    def test_archived_norm_not_applied(self):
        line = self._create_line(self.valve, 10.0)
        self.assertEqual(line.norm_time_unit, 10.0)
        norm_model = self.env["construction.product.norm"]
        # Archiving the norm removes it from the resolution and from the
        # applicable norms of the projects.
        self.general_norm.active = False
        self.assertEqual(norm_model.get_norm_time(self.valve, self.project), 0.0)
        self.assertNotIn(
            self.general_norm, norm_model._get_applicable_norms(self.project)
        )
