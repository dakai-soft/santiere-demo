# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command, fields
from odoo.tests import tagged

from odoo.addons.project_cash_flow.tests.common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestCashFlowCategoryMaterial(CashFlowCategoryCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Vendor"})
        cls.product = cls.env["product.product"].create({"name": "Cement", "type": "consu"})
        cls.task_product = cls.env["project.task.product"].create({
            "task_id": cls.task.id,
            "product_id": cls.product.id,
            "planned_qty": 1,
        })
        cls.order = cls.env["purchase.order"].create({"partner_id": cls.partner.id})
        cls.order_line = cls.env["purchase.order.line"].create({
            "order_id": cls.order.id,
            "product_id": cls.product.id,
            "product_qty": 1,
            "price_unit": 50.0,
        })

    def _post_bill(self, purchase_line=False):
        bill = self.env["account.move"].create({
            "move_type": "in_invoice",
            "partner_id": self.partner.id,
            "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({
                "product_id": self.product.id,
                "quantity": 1,
                "price_unit": 50.0,
                "tax_ids": [Command.clear()],
                "purchase_line_id": purchase_line and purchase_line.id,
                "analytic_distribution": {str(self.analytic_account.id): 100},
            })],
        })
        bill.action_post()
        return bill

    def test_bill_of_task_product_purchase_follows_budget_line(self):
        self.env["project.task.product.purchase"].create({
            "task_product_id": self.task_product.id,
            "purchase_order_line_id": self.order_line.id,
            "planned_qty": 1,
        })
        self._post_bill(self.order_line)
        self.assertEqual(self.task_product.budget_line_id.category, "material")
        self.assertEqual(self._invoiced_by_category(), {"material": -50.0})

    def test_bill_without_task_product_is_other(self):
        self._post_bill(self.order_line)
        self.assertEqual(self._invoiced_by_category(), {"other": -50.0})
