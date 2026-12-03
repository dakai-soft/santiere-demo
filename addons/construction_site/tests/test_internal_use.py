# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInternalUse(TransactionCase):
    """Goods for internal use (inventory objects, tools) are bought on their own purchase
    order and received in the internal use stock of the site."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # create_rules() would also need the consume operation of the localization
        cls.warehouse = cls.env["stock.warehouse"].create({"name": "Site IU", "code": "SIU"})
        cls.warehouse.is_construction_site = True
        cls.warehouse._create_internal_use()
        cls.project = cls.env["project.project"].create({
            "name": "Site (test)", "is_construction_site": True, "warehouse_id": cls.warehouse.id,
        })
        cls.task = cls.env["project.task"].create({"name": "Works", "project_id": cls.project.id})
        cls.vendor = cls.env["res.partner"].create({"name": "Vendor (test)"})
        cls.cement, cls.drill = cls.env["product.product"].create([
            {"name": "Cement (test)", "is_storable": True,
             "seller_ids": [(0, 0, {"partner_id": cls.vendor.id, "price": 10.0})]},
            {"name": "Drill (test)", "is_storable": True,
             "seller_ids": [(0, 0, {"partner_id": cls.vendor.id, "price": 300.0})]},
        ])

    def _line(self, product, usage):
        if not getattr(self, "procurement", None):
            self.procurement = self.env["project.site.procurement"].create({
                "project_id": self.project.id, "task_id": self.task.id,
                "warehouse_id": self.warehouse.id, "route_id": self.warehouse.buy_pull_id.route_id.id,
            })
        line = self.env["project.site.procurement.product"].create({
            "procurement_id": self.procurement.id,
            "project_id": self.project.id, "task_id": self.task.id, "product_id": product.id,
            "to_procure_qty": 2.0, "site_usage": usage,
            "task_product_id": self.env["project.task.product"].create({
                "task_id": self.task.id, "product_id": product.id, "planned_qty": 2.0}).id,
        })
        line.supplier_id = self.vendor
        return line

    def _orders(self):
        return self.env["purchase.order.line"].search(
            [("product_id", "in", (self.cement | self.drill).ids)]).order_id

    def test_setup_once(self):
        wh = self.warehouse
        self.assertEqual(wh.internal_use_location_id.location_id, wh.view_location_id)
        self.assertEqual(wh.internal_use_type_id.default_location_dest_id, wh.internal_use_location_id)
        self.assertEqual(wh.internal_use_route_id.rule_ids.action, "buy")
        route = wh.internal_use_route_id
        wh._create_internal_use()
        self.assertEqual(wh.internal_use_route_id, route, "Created once.")
        self.assertTrue(wh.internal_use_location_id._is_site_internal_use())
        self.assertFalse(wh.lot_stock_id._is_site_internal_use())

    def test_internal_use_on_its_own_purchase_order(self):
        lines = self._line(self.cement, "work") | self._line(self.drill, "internal")
        lines.runProcurement(route=self.warehouse.buy_pull_id.route_id, wh=self.warehouse)
        orders = self._orders()
        self.assertEqual(len(orders), 2, "Work and internal use never share a purchase order.")
        internal = orders.filtered(lambda o: o.site_usage == "internal")
        work = orders - internal
        self.assertEqual(internal.order_line.product_id, self.drill)
        self.assertEqual(work.order_line.product_id, self.cement)
        self.assertEqual(work.site_usage, "work")
        self.assertEqual(internal.picking_type_id, self.warehouse.internal_use_type_id)

        internal.button_confirm()
        receipt = internal.picking_ids
        self.assertEqual(receipt.location_dest_id, self.warehouse.internal_use_location_id)
        receipt.move_ids.quantity = 2.0
        receipt.move_ids.picked = True
        receipt.button_validate()
        quant = self.env["stock.quant"].search([
            ("product_id", "=", self.drill.id), ("location_id", "=", self.warehouse.internal_use_location_id.id)])
        self.assertEqual(quant.quantity, 2.0)
        self.assertEqual(receipt.move_ids.task_product_ids.task_id, self.task, "The cost stays on the task.")

    def test_internal_use_needs_the_site_warehouse(self):
        other = self.env["stock.warehouse"].create({"name": "Central", "code": "CTR"})
        with self.assertRaises(UserError):
            self._line(self.drill, "internal").runProcurement(wh=other)
