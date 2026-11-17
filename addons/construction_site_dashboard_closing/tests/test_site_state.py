# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSiteStateFromClosing(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({
            "name": "Șantier garanție (test)", "is_construction_site": True,
            "company_id": cls.env.company.id,
        })
        cls.employee = cls.env["hr.employee"].create({"name": "Tehnician (test)", "hourly_cost": 50.0})

    def _row(self):
        self.env.invalidate_all()
        return self.env["construction.site.portfolio.report"].search([("project_id", "=", self.project.id)])

    def _close(self, closing_type, days_ago, months=24):
        closing = self.env["construction.site.closing"].create({
            "project_id": self.project.id, "closing_type": closing_type, "warranty_months": months,
        })
        closing.write({"state": "closed",
                       "closed_date": fields.Date.context_today(closing) - timedelta(days=days_ago)})
        return closing

    def test_warranty_closing(self):
        self.assertEqual(self._row().site_state, "execution")
        closing = self._close("warranty", days_ago=30)
        today = fields.Date.context_today(closing)
        self.env["account.analytic.line"].create([
            {"name": "Execuție", "project_id": self.project.id, "employee_id": self.employee.id,
             "unit_amount": 10, "date": today - timedelta(days=40)},
            {"name": "Remediere", "project_id": self.project.id, "employee_id": self.employee.id,
             "unit_amount": 2, "date": today - timedelta(days=5)},
        ])
        row = self._row()
        self.assertEqual(row.site_state, "warranty")
        self.assertEqual(row.closing_date, closing.closed_date)
        self.assertEqual(row.warranty_end_date, closing.warranty_end_date)
        self.assertEqual(row.warranty_days_left, (closing.warranty_end_date - today).days)
        self.assertEqual(row.warranty_cost, 100.0, "Doar costurile de după recepție.")
        self.assertFalse(row.risk_level)

    def test_warranty_expiring(self):
        self._close("warranty", days_ago=700, months=24)
        self.assertTrue(self._row().warranty_expiring)

    def test_definitive_closing(self):
        closing = self._close("definitive", days_ago=10)
        closing.site_archived = True
        self.assertEqual(self._row().site_state, "closed")
