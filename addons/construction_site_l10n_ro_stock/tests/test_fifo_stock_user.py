# Copyright (C) 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestFifoStockUser(AccountTestInvoicingCommon):
    """Bonul de consum (FIFO pe locație) și darea în folosință le validează
    Inventar/Utilizator, ca în Odoo standard; ajustarea manuală de valoare
    rămâne la administrator."""

    @classmethod
    @AccountTestInvoicingCommon.setup_country("ro")
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        company.fifo_per_location = True
        cls.product = cls._storable("Material", "fifo")
        cls.product_avg = cls._storable("Material AVCO", "average")
        cls.warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", company.id)], limit=1
        )
        cls.consume_loc = cls.env["stock.location"].create({
            "name": "Site Consume", "usage": "production",
            "location_id": cls.warehouse.view_location_id.id,
        })
        # compania de test poate să nu aibă operațiile RO de consum și de
        # dare în folosință
        cls.consume_type = cls.warehouse.l10n_ro_consume_type_id or cls._internal_type("CONST")
        cls.warehouse.write({
            "l10n_ro_wh_consume_loc_id": cls.consume_loc.id,
            "l10n_ro_consume_type_id": cls.consume_type.id,
        })
        if not company.l10n_ro_usage_location_id:
            company._create_usage_location()
        cls.usage_type = cls.warehouse.l10n_ro_usage_type_id or cls._internal_type("USAGE")
        if not company.l10n_ro_property_stock_usage_giving_account_id:
            company.l10n_ro_property_stock_usage_giving_account_id = cls.env[
                "account.account"
            ].create({
                "name": "Obiecte de inventar în folosință", "code": "803500",
                "account_type": "off_balance",
            })
        cls.usage_account = company.l10n_ro_property_stock_usage_giving_account_id
        cls.stock_user = new_test_user(
            cls.env, "cs_ro_fifo_stock_user", company_id=company.id,
            groups="base.group_user,stock.group_stock_user",
        )
        # utilizator fără drept de stoc: validează doar printr-un apelant în
        # sudo (de ex. industry_fsm_stock: task.sudo()._validate_stock())
        cls.internal_user = new_test_user(
            cls.env, "cs_ro_fifo_internal_user", company_id=company.id,
            groups="base.group_user",
        )
        vendor = cls.env["res.partner"].create({"name": "Vendor"})
        # două straturi FIFO de câte 5 bucăți (10, 20) și 5 bucăți AVCO la 10
        for product, price in ((cls.product, 10), (cls.product, 20), (cls.product_avg, 10)):
            order = cls.env["purchase.order"].create({
                "partner_id": vendor.id,
                "picking_type_id": cls.warehouse.in_type_id.id,
                "order_line": [Command.create({
                    "product_id": product.id, "product_qty": 5, "price_unit": price,
                })],
            })
            order.button_confirm()
            order.picking_ids.move_ids.quantity = 5
            order.picking_ids.move_ids.picked = True
            order.picking_ids.button_validate()

    @classmethod
    def _storable(cls, name, cost_method):
        category = cls.env["product.category"].create({
            "name": name, "property_valuation": "real_time",
            "property_cost_method": cost_method,
        })
        return cls.env["product.product"].create({
            "name": name, "is_storable": True, "categ_id": category.id,
        })

    @classmethod
    def _internal_type(cls, code):
        return cls.env["stock.picking.type"].create({
            "name": code, "code": "internal", "sequence_code": code,
            "warehouse_id": cls.warehouse.id,
        })

    def _picking(self, user, picking_type, dest, product, qty):
        stock = self.warehouse.lot_stock_id
        picking = self.env["stock.picking"].with_user(user).create({
            "picking_type_id": picking_type.id,
            "location_id": stock.id,
            "location_dest_id": dest.id,
            "move_ids": [Command.create({
                "product_id": product.id, "product_uom_qty": qty,
                "location_id": stock.id, "location_dest_id": dest.id,
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        return picking

    def _validate(self, picking, qty):
        picking.move_ids.quantity = qty
        picking.move_ids.picked = True
        picking.button_validate()
        return picking

    def _consume(self, qty):
        picking = self._picking(
            self.stock_user, self.consume_type, self.consume_loc, self.product, qty
        )
        return self._validate(picking, qty)

    def test_stock_user_consumes_one_layer(self):
        picking = self._consume(3)
        self.assertEqual(picking.state, "done")
        self.assertAlmostEqual(sum(picking.move_ids.mapped("value")), 30)

    def test_stock_user_consumes_two_layers(self):
        picking = self._consume(8)
        self.assertEqual(picking.state, "done")
        self.assertEqual(len(picking.move_ids), 2)
        self.assertAlmostEqual(sum(picking.move_ids.mapped("value")), 110)
        # sudo nu schimbă autorul: valoarea rămâne a utilizatorului real
        values = self.env["product.value"].search([("move_id", "in", picking.move_ids.ids)])
        self.assertEqual(len(values), 2)
        self.assertEqual(values.user_id, self.stock_user)
        self.assertEqual(values.create_uid, self.stock_user)

    def test_sudo_caller_consumes_two_layers(self):
        picking = self._picking(
            self.env.user, self.consume_type, self.consume_loc, self.product, 8
        )
        picking = self._validate(picking.with_user(self.internal_user).sudo(), 8)
        self.assertEqual(picking.state, "done")
        self.assertEqual(len(picking.move_ids), 2)
        self.assertAlmostEqual(sum(picking.move_ids.mapped("value")), 110)

    def test_manual_value_stays_manager_only(self):
        move = self._consume(3).move_ids
        with self.assertRaisesRegex(AccessError, r"\(product\.value\)"):
            move.value_manual = 99

    def test_stock_user_gives_into_use(self):
        dest = self.env.company.l10n_ro_usage_location_id
        picking = self._picking(self.stock_user, self.usage_type, dest, self.product_avg, 3)
        self._validate(picking, 3)
        self.assertEqual(picking.state, "done")
        self.assertEqual(picking.move_ids.l10n_ro_move_type, "usage_giving")
        entry = picking.move_ids.sudo().l10n_ro_extra_account_move_ids
        self.assertEqual(entry.state, "posted")
        self.assertEqual(entry.create_uid, self.stock_user)
        lines = entry.line_ids.filtered(lambda line: line.account_id == self.usage_account)
        self.assertAlmostEqual(sum(lines.mapped("debit")), 30)
        self.assertAlmostEqual(sum(lines.mapped("credit")), 30)
