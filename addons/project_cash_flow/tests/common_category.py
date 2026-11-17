# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase


class CashFlowCategoryCase(TransactionCase):
    """Proiect cu cont analitic și un task, plus citirea realizatului
    din raport pe categorii."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Planul proiectelor: doar contul lui ajunge în `account_id` pe liniile
        # analitice ale facturilor; altul ajunge în `x_plan<id>_id`, pe care
        # raportul nu-l citește.
        plan, _other_plans = cls.env["account.analytic.plan"]._get_all_plans()
        cls.analytic_account = cls.env["account.analytic.account"].create({
            "name": "Cash Flow Account",
            "plan_id": plan.id,
        })
        cls.project = cls.env["project.project"].create({
            "name": "Cash Flow Project",
            "account_id": cls.analytic_account.id,
        })
        cls.task = cls.env["project.task"].create({
            "name": "Cash Flow Task",
            "project_id": cls.project.id,
        })

    def _invoiced_by_category(self):
        self.env.flush_all()
        groups = self.env["project.cash.flow.report"].formatted_read_group(
            [("project_id", "=", self.project.id), ("invoiced", "!=", 0)],
            ["category"], ["invoiced:sum"])
        return {group["category"]: group["invoiced:sum"] for group in groups}
