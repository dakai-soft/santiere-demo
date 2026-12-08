# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class Project(models.Model):
    _inherit = "project.project"

    total_paid_revenue = fields.Monetary(
        string="Collected", compute="_compute_cashflow_paid_totals",
        help="Revenue collected through payments and bank statements, in the project currency.")
    total_paid_expense = fields.Monetary(
        string="Paid", compute="_compute_cashflow_paid_totals",
        help="Expenses paid through payments and bank statements, in the project currency.")

    def _compute_cashflow_paid_totals(self):
        data = {
            (project.id, flow_type): paid
            for project, flow_type, paid in self.env["project.cash.flow.report"]._read_group(
                [("project_id", "in", self.ids)], ["project_id", "flow_type"], ["paid:sum"])
        }
        for project in self:
            project.total_paid_revenue = data.get((project.id, "in"), 0.0)
            project.total_paid_expense = abs(data.get((project.id, "out"), 0.0))
