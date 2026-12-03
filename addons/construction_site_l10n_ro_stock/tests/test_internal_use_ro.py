# Copyright (C) 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestInternalUseRo(AccountTestInvoicingCommon):
    """Internal use stock of the site: received on 303 whatever the product category,
    given into use on 603 = 303, with 8035 off balance."""

    @classmethod
    @AccountTestInvoicingCommon.setup_country("ro")
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)
        if not company.l10n_ro_usage_location_id:
            company._create_usage_location()
        if not cls.warehouse.l10n_ro_usage_type_id:
            cls.warehouse.l10n_ro_usage_type_id = cls.env["stock.picking.type"].create({
                "name": "Usage", "code": "internal", "sequence_code": "USAGE",
                "warehouse_id": cls.warehouse.id,
            })
        if not company.l10n_ro_property_stock_usage_giving_account_id:
            company.l10n_ro_property_stock_usage_giving_account_id = cls.env["account.account"].create({
                "name": "Obiecte de inventar în folosință", "code": "803500", "account_type": "off_balance",
            })
        cls.warehouse.is_construction_site = True
        cls.warehouse._create_internal_use()
        cls.location = cls.warehouse.internal_use_location_id
        category = cls.env["product.category"].create({
            "name": "Scule (test)", "property_valuation": "real_time", "property_cost_method": "fifo",
        })
        cls.drill = cls.env["product.product"].create({
            "name": "Drill (test)", "is_storable": True, "categ_id": category.id,
        })
        cls.vendor = cls.env["res.partner"].create({"name": "Vendor (test)"})

    def _account_lines(self, moves, prefix):
        lines = moves.sudo().account_move_id.line_ids | moves.sudo().l10n_ro_extra_account_move_ids.line_ids
        return lines.filtered(lambda line: line.account_id.code.startswith(prefix))

    def test_internal_use_accounts(self):
        location = self.location.with_company(self.env.company)
        self.assertTrue(location.l10n_ro_property_stock_valuation_account_id.code.startswith("303"))
        self.assertTrue(location.l10n_ro_property_account_expense_location_id.code.startswith("603"))
        self.assertEqual(self.warehouse.l10n_ro_usage_type_id.default_location_src_id, self.location)

    def test_receipt_on_303_and_usage_giving_on_603(self):
        order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "picking_type_id": self.warehouse.internal_use_type_id.id,
            "order_line": [Command.create({"product_id": self.drill.id, "product_qty": 2, "price_unit": 100})],
        })
        self.assertEqual(order.site_usage, "internal")
        order.button_confirm()
        receipt = order.picking_ids
        self.assertEqual(receipt.location_dest_id, self.location)
        receipt.move_ids.quantity = 2
        receipt.move_ids.picked = True
        receipt.button_validate()
        # the bill values the reception: 303 = 401, whatever the product category
        order.action_create_invoice()
        bill = order.invoice_ids
        bill.invoice_date = bill.date
        bill.action_post()
        product_line = bill.invoice_line_ids.filtered(lambda line: line.product_id == self.drill)
        self.assertTrue(product_line.account_id.code.startswith("303"), product_line.account_id.code)

        usage = self.env.company.l10n_ro_usage_location_id
        giving = self.env["stock.picking"].create({
            "picking_type_id": self.warehouse.l10n_ro_usage_type_id.id,
            "location_id": self.location.id,
            "location_dest_id": usage.id,
            "move_ids": [Command.create({
                "product_id": self.drill.id, "product_uom_qty": 2,
                "location_id": self.location.id, "location_dest_id": usage.id,
            })],
        })
        giving.action_confirm()
        giving.action_assign()
        giving.move_ids.quantity = 2
        giving.move_ids.picked = True
        giving.button_validate()
        self.assertEqual(giving.move_ids.l10n_ro_move_type, "usage_giving")
        self.assertAlmostEqual(sum(self._account_lines(giving.move_ids, "603").mapped("debit")), 200)
        self.assertAlmostEqual(sum(self._account_lines(giving.move_ids, "303").mapped("credit")), 200)
        self.assertAlmostEqual(sum(self._account_lines(giving.move_ids, "8035").mapped("debit")), 200)
