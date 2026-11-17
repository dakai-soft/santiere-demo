from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSiteStockFlow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Site Client"})
        cls.category = cls.env["project.category"].create({
            "name": "Site Category",
            "project_sequence_id": cls.env["ir.sequence"].create({"name": "Site Seq"}).id,
        })
        cls.supply_warehouse = cls.env["stock.warehouse"].create({"name": "Supply", "code": "SUPP"})
        cls.project = cls.env["project.project"].create({
            "name": "Site",
            "category_id": cls.category.id,
            "supply_warehouse_id": cls.supply_warehouse.id,
            "consume_loc_id": cls.env["stock.location"].create({"name": "Site Consume", "usage": "production"}).id,
            "consume_type_id": cls.env["stock.picking.type"].create({
                "name": "Site Consume", "sequence_code": "SCONS", "code": "internal",
            }).id,
            "partner_id": cls.partner.id,
        })
        cls.project.createLogistic()
        cls.warehouse = cls.project.warehouse_id
        cls.stock = cls.warehouse.lot_stock_id
        cls.input = cls.env["stock.location"].create({
            "name": "Site Input", "location_id": cls.warehouse.view_location_id.id,
        })
        cls.supplier = cls.env.ref("stock.stock_location_suppliers")
        cls.product = cls.env["product.product"].create({
            "name": "Site Material", "type": "consu", "is_storable": True,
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

    def test_site_rules_take_destination_from_rule(self):
        destinations = self.project.consume_loc_id | self.supply_warehouse.lot_stock_id
        rules = self.env["stock.rule"].search([
            ("location_src_id", "=", self.stock.id),
            ("location_dest_id", "in", destinations.ids),
        ])
        self.assertEqual(len(rules), 2)  # consume + return to supply
        self.assertTrue(all(rules.mapped("location_dest_from_rule")))

    def test_received_qty_ignores_internal_steps_and_subtracts_returns(self):
        self._done_move(self.supplier, self.input, 10)
        self._done_move(self.input, self.stock, 10)
        self._done_move(self.stock, self.supplier, 3)
        self.task_product.invalidate_recordset()
        self.assertEqual(self.task_product.received_qty, 7)

    def test_remaining_materials_skip_goods_held_for_owner(self):
        self.task_product.stock_move_ids |= self._done_move(self.supplier, self.stock, 4)
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.stock, 6, owner_id=self.partner
        )
        remaining = self.project._prepareRemainingMaterialsTransfer()
        self.assertEqual([qty for __, qty, __ in remaining], [4])
