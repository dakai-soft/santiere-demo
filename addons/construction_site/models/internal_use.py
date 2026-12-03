# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import _, api, fields, models
from odoo.exceptions import UserError

SITE_USAGE = [("work", "Work"), ("internal", "Internal Use")]


class StockWarehouse(models.Model):
    """Internal use stock of a construction site: goods the company uses on the site
    (inventory objects, tools), bought on their own purchase orders, received in their own
    location and never consumed in the work."""

    _inherit = "stock.warehouse"

    internal_use_location_id = fields.Many2one(
        "stock.location", string="Internal Use Location", readonly=True, copy=False,
        help="Goods used by the company on the site: received here, not consumed in the work.")
    internal_use_type_id = fields.Many2one(
        "stock.picking.type", string="Internal Use Receipts", readonly=True, copy=False,
        help="Receipt of the internal use goods: its own operation type, so their purchase "
             "orders are never merged with the ones for the work.")
    internal_use_route_id = fields.Many2one(
        "stock.route", string="Internal Use Buy Route", readonly=True, copy=False)

    def _create_internal_use(self):
        """Location, receipt type and buy route of the internal use goods, once per site warehouse."""
        for warehouse in self.filtered(lambda wh: wh.is_construction_site and not wh.internal_use_route_id):
            warehouse = warehouse.sudo()
            location = self.env["stock.location"].sudo().create({
                "name": _("Internal Use"),
                "usage": "internal",
                "location_id": warehouse.view_location_id.id,
                "company_id": warehouse.company_id.id,
            })
            receipt = self.env["stock.picking.type"].sudo().create({
                "name": _("Internal Use Receipts"),
                "code": "incoming",
                "sequence_code": "IU",
                "warehouse_id": warehouse.id,
                "company_id": warehouse.company_id.id,
                "default_location_dest_id": location.id,
                "sequence": (warehouse.in_type_id.sequence or 0) + 1,
            })
            route = self.env["stock.route"].sudo().create({
                "name": _("%s: Buy for Internal Use", warehouse.name),
                "product_selectable": False,
                "product_categ_selectable": False,
                "warehouse_selectable": False,
                "company_id": warehouse.company_id.id,
                "rule_ids": [(0, 0, {
                    "name": _("%s: Buy for Internal Use", warehouse.name),
                    "action": "buy",
                    "picking_type_id": receipt.id,
                    "location_dest_id": location.id,
                    "warehouse_id": warehouse.id,
                    "company_id": warehouse.company_id.id,
                })],
            })
            warehouse.write({
                "internal_use_location_id": location.id,
                "internal_use_type_id": receipt.id,
                "internal_use_route_id": route.id,
            })
            warehouse._after_create_internal_use()

    def _after_create_internal_use(self):
        """Extension point: localization settings of the internal use location."""

    def create_rules(self):
        res = super().create_rules()
        self._create_internal_use()
        return res


class StockLocation(models.Model):
    _inherit = "stock.location"

    def _is_site_internal_use(self):
        """The internal use location of a site warehouse, or one of its children."""
        self.ensure_one()
        internal = self.warehouse_id.internal_use_location_id
        return bool(internal) and self.parent_path.startswith(internal.parent_path)


class ProcurementProduct(models.Model):
    _inherit = "project.site.procurement.product"

    site_usage = fields.Selection(
        SITE_USAGE, string="Usage", default="work", required=True,
        help="Work: goods for the work, the usual flow.\n"
             "Internal Use: goods the company uses on the site (inventory objects, tools): "
             "bought on their own purchase order and received in the internal use stock of "
             "the site, never consumed in the work.")

    def runProcurement(self, route=None, wh=None):
        internal = self.filtered(lambda line: line.site_usage == "internal")
        if not internal:
            return super().runProcurement(route=route, wh=wh)
        warehouse = wh or internal.task_id.project_id.warehouse_id[:1]
        if not warehouse.internal_use_route_id:
            raise UserError(_(
                "Internal use goods are bought for the site warehouse only, and %s has no "
                "internal use stock.", warehouse.display_name or _("this warehouse")))
        if route and route.rule_ids.filtered(lambda rule: rule.action != "buy"):
            raise UserError(_("Internal use goods are bought: choose the buy route."))
        res = (self - internal) and super(ProcurementProduct, self - internal).runProcurement(route=route, wh=wh)
        super(ProcurementProduct, internal.with_context(site_internal_use=True)).runProcurement(
            route=warehouse.internal_use_route_id, wh=warehouse)
        return res

    def launch_replenishment(self, qty, replenishment, wh=None, route=None, location=None,
                             planned_date=None, name=None):
        if self.env.context.get("site_internal_use") and wh:
            location = wh.internal_use_location_id
        return super().launch_replenishment(
            qty, replenishment, wh=wh, route=route, location=location, planned_date=planned_date, name=name)


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    site_usage = fields.Selection(
        SITE_USAGE, string="Site Usage", compute="_compute_site_usage", store=True,
        help="Internal Use: received in the internal use stock of the site, not consumed in the work.")

    @api.depends("picking_type_id")
    def _compute_site_usage(self):
        internal_types = self.env["stock.warehouse"].sudo().search(
            [("internal_use_type_id", "in", self.picking_type_id.ids)]).internal_use_type_id
        for order in self:
            order.site_usage = "internal" if order.picking_type_id in internal_types else "work"

    def _get_destination_location(self):
        # the site stock of the task is for the work: internal use goods go to their own location
        if self.site_usage == "internal":
            return self.picking_type_id.default_location_dest_id.id
        return super()._get_destination_location()
