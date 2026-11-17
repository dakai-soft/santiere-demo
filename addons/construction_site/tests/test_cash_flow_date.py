# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import date, timedelta

from odoo import Command, fields
from odoo.tests import tagged

from .common_cash_flow_date import CashFlowDateCase


@tagged("post_install", "-at_install")
class TestCashFlowDateMaterial(CashFlowDateCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {"name": "Ciment", "type": "consu", "standard_price": 10.0})

    def _material(self, task=None, **values):
        return self.env["project.task.product"].create({
            "task_id": (task or self.task).id,
            "product_id": self.product.id,
            "planned_qty": 3,
            "planned_date": "2027-03-05",
            **values,
        })

    def test_line_takes_planned_date(self):
        line = self._material().budget_line_id
        self.assertEqual(line.date, date(2027, 3, 5))
        self.assertEqual(line.amount, -30.0)

    def test_line_follows_planned_date(self):
        material = self._material()
        material.planned_date = "2027-04-01"
        self.assertEqual(material.budget_line_id.date, date(2027, 4, 1))

    def test_write_without_date_keeps_date(self):
        material = self._material()
        line = material.budget_line_id
        material.planned_qty = 4
        self.assertEqual(line.date, date(2027, 3, 5))
        self.assertEqual(line.amount, -40.0)
        # o dată corectată pe linie rămâne până se mută resursa
        line.date = "2027-03-31"
        material.write({"planned_qty": 5, "remarks": "livrare in doua transe"})
        self.assertEqual(line.date, date(2027, 3, 31))
        material.planned_date = "2027-03-10"
        self.assertEqual(line.date, date(2027, 3, 10))

    def test_task_move_moves_line(self):
        material = self._material()
        self.task.write({
            "planned_date_begin": "2027-05-03 10:00:00",
            "date_deadline": "2027-05-20 10:00:00",
        })
        self.assertEqual(material.planned_date, date(2027, 5, 3))
        self.assertEqual(material.budget_line_id.date, date(2027, 5, 3))
        self.assertEqual(self.manual_line.date, date(2027, 1, 15))

    def test_material_without_date_takes_task_day(self):
        """Creat fără dată (import, vânzare, cod, formular): ziua sarcinii, nu azi."""
        values = {"product_id": self.product.id, "planned_qty": 3}
        TP = self.env["project.task.product"]
        materials = TP.create({"task_id": self.task.id, **values})
        materials |= TP.with_context(default_task_id=self.task.id).create(values)
        self.task.task_product_ids = [Command.create(values)]
        materials |= self.task.task_product_ids
        self.assertEqual(len(materials), 3)
        for material in materials:
            self.assertEqual(material.planned_date, date(2027, 3, 2))
            self.assertEqual(material.budget_line_id.date, date(2027, 3, 2))

    def test_fallback_without_planned_date(self):
        """Fără dată pe resursă nici pe sarcină: data de azi, care urmează
        sarcina când aceasta primește date (termenul, apoi începutul)."""
        task = self._undated_task(date_deadline="2027-06-30 10:00:00")
        material = self._material(task, planned_date=False)
        self.assertEqual(material.planned_date, date(2027, 6, 30))
        self.assertEqual(material.budget_line_id.date, date(2027, 6, 30))
        task = self._undated_task()
        material = self._material(task, planned_date=False)
        self.assertFalse(material.planned_date)
        line = material.budget_line_id
        self.assertEqual(line.date, fields.Date.context_today(line))
        task.date_deadline = "2027-07-15 10:00:00"
        self.assertEqual(line.date, date(2027, 7, 15))
        task.write({"planned_date_begin": "2027-07-01 10:00:00"})
        self.assertEqual(material.planned_date, date(2027, 7, 1))
        self.assertEqual(line.date, date(2027, 7, 1))

    def test_task_day_ignores_user_timezone(self):
        """Ziua sarcinii e data UTC (ca la mutarea sarcinii), deci aceeași
        pentru orice utilizator și pentru migrare."""
        task = self._undated_task(
            planned_date_begin="2027-03-01 22:30:00", date_deadline="2027-03-10 10:00:00")
        material = self._material(task, planned_date=False).with_context(tz="Europe/Bucharest")
        self.assertEqual(material.planned_date, date(2027, 3, 1))
        material.planned_date = False
        self.assertEqual(material.budget_line_id.date, date(2027, 3, 1))
        self.assertEqual(material._fix_budget_line_dates(), 0)
        self.assertEqual(material.with_context(tz="UTC")._fix_budget_line_dates(), 0)

    def test_amount_follows_recomputed_cost(self):
        material = self._material()
        self.product.standard_price = 12.0
        self.assertEqual(material.material_planned_cost, -36.0)
        self.assertEqual(material.budget_line_id.amount, -36.0)
        self.assertEqual(self.manual_line.amount, -77.0)

    def test_migration_dates_old_lines(self):
        self._assert_migration_fixes(
            "construction_site/migrations/19.0.0.4.11/end-migration.py",
            self._material(), date(2027, 3, 5))

    def test_migration_releases_stale_notifications(self):
        """Cu notificările de cash flow instalate: linia mutată în viitor iese
        de pe activitatea făcută pentru ziua modificării (cron-ul o notifică
        din nou la timp), cea mutată în trecut rămâne pe ea, iar activitatea
        rămasă fără linii se șterge."""
        BL = self.env["project.cashflow.budget.line"]
        if "cashflow_notification_activity_id" not in BL._fields:
            self.skipTest("project_cash_flow_notification nu este instalat")
        today = fields.Date.context_today(BL)
        future = self._material()
        past = self._material(planned_date=today - timedelta(days=30))
        alone = self._material(planned_date="2027-04-01")
        shared = (future | past).budget_line_id
        shared.date = today
        alone.budget_line_id.date = today - timedelta(days=1)
        # cum le-a programat cron-ul pe codul vechi: a doua linie din aceeași zi
        # se atașează activității primei
        for line in (*shared, alone.budget_line_id):
            line._schedule_cashflow_notifications()
        activity = shared.cashflow_notification_activity_id
        lone_activity = alone.budget_line_id.cashflow_notification_activity_id
        self.assertEqual(len(activity), 1)
        self.assertTrue(lone_activity)

        self.assertEqual((future | past | alone)._fix_budget_line_dates(), 3)
        self.assertFalse(future.budget_line_id.cashflow_notification_activity_id)
        self.assertFalse(alone.budget_line_id.cashflow_notification_activity_id)
        self.assertEqual(past.budget_line_id.cashflow_notification_activity_id, activity)
        self.assertIn("covers 1 budget line", str(activity.note))
        self.assertFalse(lone_activity.exists())
