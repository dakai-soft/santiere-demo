# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import RedirectWarning, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


# Checks of this module; the ones added by other installed modules
# (e.g. the construction book) are not under test here.
BASE_CHECKS = {
    "stock_remaining", "stock_open_moves", "stock_to_consume",
    "accounting_stock_value", "accounting_consumption",
    "sale_to_invoice", "sale_draft_invoices", "sale_settlement",
    "purchase_to_receive", "purchase_to_bill", "purchase_draft_bills",
}


@tagged("post_install", "-at_install")
class TestSiteClosing(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Site Client"})
        cls.category = cls.env["project.category"].create({
            "name": "Site Category",
            "project_sequence_id": cls.env["ir.sequence"].create({"name": "Site Seq"}).id,
        })
        cls.supply_warehouse = cls.env["stock.warehouse"].create({"name": "Supply", "code": "SUPP"})
        if not cls.env["stock.location"].search([("usage", "=", "transit")], limit=1):
            cls.env["stock.location"].create({"name": "Inter-warehouse transit", "usage": "transit"})
        cls.project = cls.env["project.project"].create({
            "name": "Site",
            "is_construction_site": True,
            "category_id": cls.category.id,
            "supply_warehouse_id": cls.supply_warehouse.id,
            "consume_loc_id": cls.env["stock.location"].create({"name": "Site Consume", "usage": "production"}).id,
            "consume_type_id": cls.env["stock.picking.type"].create({
                "name": "Site Consume", "sequence_code": "SCONS", "code": "internal",
            }).id,
            "partner_id": cls.partner.id,
            "account_id": cls.env["account.analytic.account"].create({
                "name": "Site Analytic",
                "plan_id": cls.env["account.analytic.plan"].create({"name": "Sites"}).id,
            }).id,
        })
        cls.project.createLogistic()
        cls.warehouse = cls.project.warehouse_id
        cls.stock = cls.warehouse.lot_stock_id
        cls.supplier = cls.env.ref("stock.stock_location_suppliers")
        cls.product = cls.env["product.product"].create({
            "name": "Site Material", "type": "consu", "is_storable": True, "standard_price": 5,
        })
        cls.task = cls.env["project.task"].create({"name": "Task", "project_id": cls.project.id})
        cls.task_product = cls.env["project.task.product"].create({
            "task_id": cls.task.id, "product_id": cls.product.id, "planned_qty": 10,
        })

    def _done_move(self, src, dest, qty):
        move = self.env["stock.move"].create({
            "product_id": self.product.id,
            "product_uom": self.product.uom_id.id,
            "product_uom_qty": qty,
            "location_id": src.id,
            "location_dest_id": dest.id,
            "task_product_ids": [(4, self.task_product.id)],
        })
        move._action_confirm()
        move._action_assign()
        move.quantity = qty
        move.picked = True
        move._action_done()
        return move

    def _validate_open_moves(self):
        moves = self.project._get_site_open_moves()
        moves._action_assign()
        for move in moves:
            move.quantity = move.product_uom_qty
        moves.picked = True
        moves._action_done()

    def _closing(self):
        action = self.project.action_open_site_closing()
        closing = self.env["construction.site.closing"].browse(action["res_id"])
        closing.check_ids.filtered(
            lambda c: c.code not in BASE_CHECKS and c.result != "reviewed"
        ).action_mark_reviewed()
        return closing

    def _results(self, closing):
        return {check.code: check.result for check in closing.check_ids if check.code in BASE_CHECKS}

    def test_empty_site_closes(self):
        closing = self._closing()
        self.assertEqual(closing.state, "new")
        self.assertEqual(self._results(closing), {
            "stock_remaining": "reviewed",
            "stock_open_moves": "reviewed",
            "stock_to_consume": "reviewed",
            "accounting_stock_value": "reviewed",
            "accounting_consumption": "reviewed",
            "sale_to_invoice": "reviewed",
            "sale_draft_invoices": "reviewed",
            "purchase_to_receive": "reviewed",
            "purchase_to_bill": "reviewed",
            "purchase_draft_bills": "reviewed",
        })
        self.assertEqual(self._closing(), closing)  # one closing per site
        with self.assertRaises(UserError):
            closing.action_close()  # not validated
        closing.action_validate()
        self.assertEqual(closing.state, "reviewed")

        account = self.project.account_id
        consume_loc = self.project.consume_loc_id
        closing.action_close()
        self.assertEqual(closing.state, "closed")
        self.assertFalse(self.warehouse.active)
        self.assertFalse(self.warehouse.view_location_id.active)
        routes = self.env["stock.route"].search([("warehouse_ids", "in", self.warehouse.ids)])
        buy = self.env.ref("purchase_stock.route_warehouse0_buy")
        self.assertFalse(routes - buy)  # Buy is shared by every warehouse
        self.assertTrue(consume_loc.active)  # outside the warehouse: may serve other flows
        self.assertFalse(self.project.active)
        self.assertFalse(self.task.active)
        self.assertFalse(account.active)
        self.assertIn("Construction site closed", self.project.message_ids[0].body)

        closing.action_reopen()
        self.assertEqual(closing.state, "new")
        self.assertTrue(self.project.active)
        self.assertTrue(self.task.active)
        self.assertTrue(self.warehouse.active)
        self.assertTrue(account.active)

    def test_closing_name_follows_the_project(self):
        closing = self._closing()
        self.project.name = "[NEW/001] Renamed Site"
        self.assertIn("[NEW/001] Renamed Site", closing.name)

    def test_warranty_closing_keeps_site(self):
        warranty = self.env.ref("construction_site_closing.project_stage_warranty")
        stage = self.project.stage_id
        closing = self._closing()
        closing.closing_type = "warranty"
        closing.action_validate()
        closing.action_close()
        self.assertEqual(closing.state, "closed")
        self.assertEqual(self.project.stage_id, warranty)
        self.assertTrue(self.project.active)
        self.assertTrue(self.warehouse.active)
        self.assertFalse(closing.site_archived)
        self.assertEqual(
            closing.warranty_end_date,
            fields.Date.add(closing.closed_date, months=closing.warranty_months),
            "The warranty ends warranty_months after the closing date.",
        )
        closing.warranty_months = 36
        self.assertEqual(closing.warranty_end_date, fields.Date.add(closing.closed_date, months=36))

        closing.action_close_definitively()
        self.assertTrue(closing.site_archived)
        self.assertFalse(self.project.active)
        self.assertFalse(self.warehouse.active)
        with self.assertRaises(UserError):
            closing.action_close_definitively()

        closing.action_reopen()
        self.assertTrue(self.project.active)
        self.assertTrue(self.warehouse.active)
        self.assertEqual(self.project.stage_id, stage)

    def test_consume_remaining_materials(self):
        self._done_move(self.supplier, self.stock, 10)
        closing = self._closing()
        results = self._results(closing)
        self.assertEqual(results["stock_remaining"], "anomaly")
        self.assertEqual(results["stock_to_consume"], "anomaly")
        self.assertEqual(results["accounting_stock_value"], "anomaly")
        self.assertIn("50", closing.check_ids.filtered(lambda c: c.code == "accounting_stock_value").message)
        with self.assertRaises(UserError):
            closing.action_validate()
        with self.assertRaises(UserError):
            closing.action_archive_warehouse()

        closing.action_consume_remaining()
        moves = self.project._get_site_open_moves()
        self.assertEqual(moves.location_dest_id, self.project.consume_loc_id)
        self.assertEqual(sum(moves.mapped("product_uom_qty")), 10)
        open_check = closing.check_ids.filtered(lambda c: c.code == "stock_open_moves")
        self.assertEqual(open_check.result, "anomaly")
        self.assertEqual(open_check.action_review()["res_model"], "stock.picking")
        with self.assertRaises(RedirectWarning) as error:
            closing.action_consume_remaining()  # would consume the same materials twice
        message, action = error.exception.args[:2]
        self.assertIn(moves.picking_id.name, message)
        self.assertEqual(action["res_model"], "stock.picking")
        with self.assertRaises(RedirectWarning):
            closing.action_return_remaining()

        self._validate_open_moves()
        closing.refresh_checks()
        results = self._results(closing)
        self.assertEqual(results["stock_remaining"], "reviewed")
        self.assertEqual(results["stock_to_consume"], "reviewed")
        self.assertEqual(results["accounting_stock_value"], "reviewed")
        # periodic valuation: the consumption has no journal entry to compare, to review by hand
        consumption = closing.check_ids.filtered(lambda c: c.code == "accounting_consumption")
        self.assertEqual(consumption.result, "todo")
        self.assertIn("50", consumption.message)
        with self.assertRaises(UserError):
            closing.action_validate()
        consumption.action_mark_reviewed()
        closing.refresh_checks()
        self.assertEqual(consumption.result, "reviewed")  # kept by the refresh
        self.assertEqual(consumption.approver_ids, self.env.user)
        closing.action_validate()
        self.assertEqual(closing.state, "reviewed")

    def test_manual_result_reset(self):
        self._done_move(self.supplier, self.stock, 2)
        closing = self._closing()
        check = closing.check_ids.filtered(lambda c: c.code == "stock_remaining")
        check.action_mark_reviewed()
        self.assertEqual(check.result, "reviewed")
        self.assertFalse(check.refresh_result)
        self.assertIn("No stock left on site", closing.message_ids[0].body)
        check.action_reset_result()
        self.assertEqual(check.result, "anomaly")
        self.assertFalse(check.approver_ids)
        closing.check_ids.filtered(lambda c: c.result != "reviewed").action_mark_reviewed()
        closing.action_validate()
        with self.assertRaises(UserError):
            check.action_mark_reviewed()  # frozen once validated
        closing.action_reset()
        self.assertEqual(closing.state, "new")
        self.assertEqual(check.result, "reviewed")  # set by hand, kept

    def test_return_remaining_materials(self):
        self.env["project.task.product"].create({
            "task_id": self.task.id, "product_id": self.product.id, "planned_qty": 5,
        })
        self._done_move(self.supplier, self.stock, 4)
        closing = self._closing()
        closing.action_return_remaining()
        moves = self.project._get_site_open_moves()
        self.assertEqual(moves.location_dest_id, self.supply_warehouse.lot_stock_id)
        self.assertEqual(sum(moves.mapped("product_uom_qty")), 4)  # once, not per task line
        self._validate_open_moves()
        closing.refresh_checks()
        self.assertEqual(self._results(closing)["stock_remaining"], "reviewed")

    def test_nothing_to_consume_or_return(self):
        closing = self._closing()
        with self.assertRaises(UserError):
            closing.action_consume_remaining()
        with self.assertRaises(UserError):
            closing.action_return_remaining()

    def test_shared_consume_location(self):
        other = self.env["stock.move"].create({
            "product_id": self.product.id,
            "product_uom": self.product.uom_id.id,
            "product_uom_qty": 1,
            "location_id": self.supply_warehouse.lot_stock_id.id,
            "location_dest_id": self.project.consume_loc_id.id,
        })
        other._action_confirm()
        self.assertEqual(self._results(self._closing())["stock_open_moves"], "reviewed")

    def test_project_without_company(self):
        self.project.write({"account_id": False, "company_id": False})
        closing = self._closing()
        self.assertEqual(closing.company_id, self.env.company)
        self.assertEqual(self._results(closing)["accounting_stock_value"], "reviewed")

    def test_construction_manager_closes_site(self):
        user = new_test_user(
            self.env, "site_manager",
            groups="construction_site.group_construction_manager,project.group_project_user,"
                   "stock.group_stock_user",
        )
        self.project.message_subscribe(user.partner_id.ids)  # a project user sees the projects he follows
        closing = self.project.with_user(user).action_open_site_closing()
        closing = self.env["construction.site.closing"].with_user(user).browse(closing["res_id"])
        self._closing()  # other modules' checks reviewed, as in the other tests
        closing.action_validate()
        closing.action_close()
        self.assertFalse(self.project.active)
        self.assertFalse(self.warehouse.active)
        self.assertEqual(closing.closed_by_id, user)
        closing.action_reopen()
        self.assertTrue(self.project.active)

    def test_sale_left_to_invoice(self):
        service = self.env["product.product"].create({
            "name": "Site Works", "type": "service", "invoice_policy": "order", "list_price": 1000,
        })
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {
                "product_id": service.id, "product_uom_qty": 1, "price_unit": 1000,
                "analytic_distribution": {str(self.project.account_id.id): 100},
            })],
        })
        order.action_confirm()  # linked by the analytic account only
        closing = self._closing()
        check = closing.check_ids.filtered(lambda c: c.code == "sale_to_invoice")
        self.assertEqual(check.result, "anomaly")
        self.assertIn("1,000.00", check.message)
        self.assertEqual(check.action_review()["res_id"], order.id)

        order._create_invoices()
        closing.refresh_checks()
        results = self._results(closing)
        self.assertEqual(results["sale_to_invoice"], "anomaly")  # a draft invoices nothing yet
        self.assertEqual(results["sale_draft_invoices"], "anomaly")
        order.invoice_ids.action_post()
        closing.refresh_checks()
        results = self._results(closing)
        self.assertEqual(results["sale_to_invoice"], "reviewed")
        self.assertEqual(results["sale_draft_invoices"], "reviewed")

    def test_manager_without_sales_rights_sees_sales(self):
        user = new_test_user(
            self.env, "site_manager_no_sales",
            groups="construction_site.group_construction_manager,project.group_project_user,"
                   "stock.group_stock_user",
        )
        self.project.message_subscribe(user.partner_id.ids)
        service = self.env["product.product"].create({
            "name": "Site Works", "type": "service", "invoice_policy": "order",
        })
        self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {
                "product_id": service.id, "product_uom_qty": 1, "price_unit": 1000,
                "analytic_distribution": {str(self.project.account_id.id): 100},
            })],
        }).action_confirm()
        action = self.project.with_user(user).action_open_site_closing()
        closing = self.env["construction.site.closing"].with_user(user).browse(action["res_id"])
        self.assertEqual(self._results(closing)["sale_to_invoice"], "anomaly")

    def test_zero_value_consumption_needs_no_entry(self):
        self.product.standard_price = 0
        self._done_move(self.supplier, self.stock, 10)
        self._done_move(self.stock, self.project.consume_loc_id, 10)
        StockMove = self.env.registry["stock.move"]
        with patch.object(StockMove, "_should_create_account_move", lambda move: True):
            results = self._results(self._closing())
        self.assertEqual(results["accounting_consumption"], "reviewed")

    def test_settlement_left_to_invoice(self):
        self.assertNotIn("sale_settlement", self._results(self._closing()))  # site not invoiced by settlement
        self.env["project.site.invoice"].create({"project_id": self.project.id})
        self.task.write({"planned_revenue": 1000, "planned_revenue_company": 1000})
        closing = self._closing()
        check = closing.check_ids.filtered(lambda c: c.code == "sale_settlement")
        self.assertEqual(check.result, "anomaly")
        self.assertIn("1,000.00", check.message)
        self.assertEqual(check.action_review()["res_id"], self.task.id)

    def test_purchase_received_and_billed(self):
        vendor = self.env["res.partner"].create({"name": "Vendor"})
        order = self.env["purchase.order"].create({
            "partner_id": vendor.id,
            "order_line": [(0, 0, {
                "product_id": self.product.id, "product_qty": 3, "price_unit": 5,
                "project_id": self.project.id,
            })],
        })
        order.button_confirm()
        closing = self._closing()
        self.assertEqual(self._results(closing)["purchase_to_receive"], "anomaly")

        order.picking_ids.move_ids.quantity = 3
        order.picking_ids.button_validate()
        closing.refresh_checks()
        results = self._results(closing)
        self.assertEqual(results["purchase_to_receive"], "reviewed")
        self.assertEqual(results["purchase_to_bill"], "anomaly")

        order.action_create_invoice()
        order.invoice_ids.line_ids.analytic_distribution = False  # found through the purchase line
        closing.refresh_checks()
        results = self._results(closing)
        self.assertEqual(results["purchase_to_bill"], "reviewed")
        self.assertEqual(results["purchase_draft_bills"], "anomaly")

        order.invoice_ids.invoice_date = "2026-01-01"
        order.invoice_ids.action_post()
        closing.refresh_checks()
        self.assertEqual(self._results(closing)["purchase_draft_bills"], "reviewed")

    def test_service_purchase_not_received(self):
        service = self.env["product.product"].create({
            "name": "Crane rental", "type": "service", "purchase_method": "receive",
        })
        order = self.env["purchase.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {
                "product_id": service.id, "product_qty": 1, "price_unit": 300, "project_id": self.project.id,
            })],
        })
        order.button_confirm()
        self.assertEqual(self._results(self._closing())["purchase_to_receive"], "anomaly")

    def test_sale_in_foreign_currency(self):
        company = self.env.company
        foreign = self.env.ref("base.EUR") if company.currency_id != self.env.ref("base.EUR") else self.env.ref("base.USD")
        foreign.active = True
        self.env["res.currency.rate"].create({
            "currency_id": foreign.id, "company_id": company.id, "rate": 0.2, "name": fields.Date.today(),
        })
        pricelist = self.env["product.pricelist"].create({"name": "Foreign", "currency_id": foreign.id})
        service = self.env["product.product"].create({"name": "Site Works", "type": "service", "invoice_policy": "order"})
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "pricelist_id": pricelist.id,
            "order_line": [(0, 0, {"product_id": service.id, "product_uom_qty": 1, "price_unit": 100})],
        })
        order.action_confirm()
        self.project.sale_line_id = order.order_line
        check = self._closing().check_ids.filtered(lambda c: c.code == "sale_to_invoice")
        self.assertIn("500.00", check.message)
