# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import date

from odoo import fields
from odoo.modules.module import load_script
from odoo.tests import TransactionCase


class CashFlowDateCase(TransactionCase):
    """Sarcină planificată 2-20 martie 2027 (ore de mijloc de zi, aceeași dată
    în orice fus orar european) și o linie manuală de cash flow pe ea."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({"name": "Cash flow date"})
        cls.task = cls.env["project.task"].create({
            "name": "Turnare planseu",
            "project_id": cls.project.id,
            "planned_date_begin": "2027-03-02 10:00:00",
            "date_deadline": "2027-03-20 10:00:00",
        })
        cls.manual_line = cls.env["project.cashflow.budget.line"].create({
            "name": "Avans manual",
            "task_id": cls.task.id,
            "project_id": cls.project.id,
            "date": "2027-01-15",
            "category": "other",
            "type": "expense",
            "amount": -77.0,
        })

    def _undated_task(self, **values):
        return self.env["project.task"].create(
            {"name": "Fara date", "project_id": self.project.id, **values})

    def _assert_migration_fixes(self, migration, resource, expected):
        """Linie datată cu ziua ultimei modificări (codul vechi) -> migrarea o
        readuce la data planificată; a doua rulare nu mai găsește nimic."""
        today = fields.Date.context_today(resource)
        resource.budget_line_id.date = today
        load_script(migration, "cash_flow_date_migration").migrate(self.env.cr, None)
        self.assertEqual(resource.budget_line_id.date, expected)
        self.assertEqual(resource._fix_budget_line_dates(), 0)
        self.assertEqual(self.manual_line.date, date(2027, 1, 15))
        self.assertEqual(self.manual_line.amount, -77.0)
