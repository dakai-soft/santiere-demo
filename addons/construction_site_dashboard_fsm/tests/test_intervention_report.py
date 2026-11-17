# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInterventionReport(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.site = cls.env["project.project"].create({
            "name": "Clădire (test)", "is_construction_site": True, "allow_timesheets": True,
            "company_id": cls.env.company.id,
        })
        cls.employee = cls.env["hr.employee"].create({"name": "Tehnician (test)", "hourly_cost": 50.0})
        cls.execution_task = cls.env["project.task"].create({"name": "Structură", "project_id": cls.site.id})
        # Task-urile de execuție (inclusiv cele create automat) există dinainte de recepție.
        cls.env.flush_all()
        cls.env.cr.execute("UPDATE project_task SET create_date = NOW() - interval '60 days' WHERE project_id = %s",
                           (cls.site.id,))
        closing = cls.env["construction.site.closing"].create({
            "project_id": cls.site.id, "closing_type": "warranty", "warranty_months": 12})
        closing._close_site()
        cls.today = fields.Date.context_today(closing)
        closing.write({"state": "closed", "closed_date": cls.today - timedelta(days=1)})

    def _intervention(self, under_warranty, hours):
        task = self.env["project.task"].create({
            "name": "Intervenție", "project_id": self.site.id, "under_warranty": under_warranty})
        self.env["account.analytic.line"].create({
            "name": "Intervenție", "task_id": task.id, "project_id": self.site.id,
            "employee_id": self.employee.id, "unit_amount": hours, "date": self.today,
        })
        return task

    def test_interventions_after_reception(self):
        self.assertTrue(self.site.is_fsm)
        warranty = self._intervention(True, 3)
        billable = self._intervention(False, 1)
        self.env.invalidate_all()
        Report = self.env["construction.site.intervention.report"]
        rows = Report.search([("project_id", "=", self.site.id)])
        self.assertEqual(rows.task_id, warranty | billable,
                         "Doar task-urile de după recepție sunt intervenții.")
        row = rows.filtered(lambda r: r.task_id == warranty)
        self.assertEqual(row.billing, "warranty")
        self.assertEqual(row.cost, 150.0)
        self.assertEqual(row.site_state, "warranty")
        portfolio = self.env["construction.site.portfolio.report"].search([("project_id", "=", self.site.id)])
        self.assertEqual(portfolio.warranty_cost, 200.0,
                         "Pontajele intervențiilor sunt pe șantier, deci în costul după recepție.")
