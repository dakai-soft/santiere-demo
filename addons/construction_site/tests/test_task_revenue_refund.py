# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestTaskRevenueRefund(AccountTestInvoicingCommon):
    """Venitul realizat al sarcinii: factura client îl crește, nota de credit îl scade."""

    @classmethod
    def get_default_groups(cls):
        return super().get_default_groups() | cls.quick_ref("project.group_project_manager")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({"name": "Șantier"})
        cls.task = cls.env["project.task"].create({"name": "Lucrare", "project_id": cls.project.id})

    def _post(self, move_type, amount):
        move = self.init_invoice(move_type, amounts=[amount])
        move.invoice_line_ids.task_id = self.task
        move.action_post()
        return move

    def test_refund_reduces_revenue(self):
        self._post("out_invoice", 1000.0)
        self.assertEqual(self.task.revenue, 1000.0)
        self._post("out_refund", 300.0)
        self.assertEqual(self.task.revenue, 700.0)
        self.assertEqual(self.task.revenue_company, 700.0)

    def test_reversed_invoice_cancels_revenue(self):
        invoice = self._post("out_invoice", 500.0)
        invoice._reverse_moves(cancel=True)
        self.assertEqual(self.task.revenue, 0.0)
