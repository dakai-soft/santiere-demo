# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase


class TestEquipmentAnalyticLineUom(TransactionCase):
    """Regression test: the analytic line generated for an equipment line
    used to receive a product.template id in product_uom_id, breaking the
    foreign key towards uom_uom on databases where that id did not exist
    as a unit of measure."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plan = cls.env["account.analytic.plan"].create({"name": "Test Plan"})
        cls.analytic_account = cls.env["account.analytic.account"].create({
            "name": "Test Analytic Account",
            "plan_id": cls.plan.id,
        })
        cls.project = cls.env["project.project"].create({
            "name": "Test Project",
            "account_id": cls.analytic_account.id,
        })
        cls.task = cls.env["project.task"].create({
            "name": "Test Task",
            "project_id": cls.project.id,
        })
        cls.equipment = cls.env["maintenance.equipment"].create({
            "name": "Excavator",
        })

    def test_analytic_line_uses_hour_uom(self):
        line = self.env["project.task.equipment"].create({
            "task_id": self.task.id,
            "equipment_id": self.equipment.id,
            "planned_hours": 8.0,
            "effective_hours": 2.0,
        })
        analytic = line.analytic_account_line_id
        self.assertTrue(analytic, "The analytic line was not created")
        self.assertEqual(
            analytic.product_uom_id,
            self.env.ref("uom.product_uom_hour"),
            "The analytic line of an equipment must be measured in hours",
        )

    def test_analytic_line_uom_self_heals_on_write(self):
        # Lines created before the fix may carry a wrong uom on their
        # analytic line (on databases where the FK happened to pass):
        # the update branch of syncAnalyticLines must correct it.
        line = self.env["project.task.equipment"].create({
            "task_id": self.task.id,
            "equipment_id": self.equipment.id,
            "planned_hours": 8.0,
            "effective_hours": 2.0,
        })
        analytic = line.analytic_account_line_id
        analytic.product_uom_id = self.env.ref("uom.product_uom_unit")
        # Any write on the line resynchronizes the analytic line.
        line.write({"effective_hours": 3.0})
        self.assertEqual(
            analytic.product_uom_id, self.env.ref("uom.product_uom_hour")
        )
        self.assertEqual(analytic.unit_amount, 3.0)
