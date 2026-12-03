from odoo import fields, models, api, _
from odoo.exceptions import AccessError, UserError
import logging


class Project(models.Model):
    _inherit = "project.project"

    warehouse_id = fields.Many2one("stock.warehouse", "Stock Warehouse")
    supply_warehouse_id = fields.Many2one("stock.warehouse", "Supply Warehouse")
    consume_loc_id = fields.Many2one("stock.location", string="Consume Location")
    consume_type_id = fields.Many2one("stock.picking.type", string="Consume Type")

    def _after_create_logistic_warehouse(self, wh):
        pass

    def createLogistic(self):
        logging.info('create logistic method')
        if not self.env.user.has_group('construction_site.group_construction_manager'):
            raise AccessError(_("Only a Construction Site Administrator can generate the warehouse."))
        # depozitul, locatiile si rutele cer Inventar: Administrator; dreptul
        # de a le genera il da rolul de Administrator santier
        return self.sudo()._createLogistic()

    def _createLogistic(self):
        if not self.category_id:
            raise UserError(_("Project Category is required!"))
        if not self.category_id.project_sequence_id:
            raise UserError(_("Project Category Sequence is required!"))
        if not self.supply_warehouse_id:
            raise UserError(_("Project Category Supply Warehouse is required!"))

        l10n_ro_installed = self.env['ir.module.module'].sudo().search_count([
            ('name', '=', 'l10n_ro_stock'), ('state', '=', 'installed')
        ]) > 0

        if not l10n_ro_installed:
            if not self.consume_loc_id:
                raise UserError(_("Consume Location is required!"))
            if not self.consume_type_id:
                raise UserError(_("Consume Type is required!"))

        values = {
            'name': self.name,
            'project_id': self.id,
            'code': self.sudo().category_id.project_sequence_id.next_by_id(),
            'is_construction_site': True,
            'buy_to_resupply': True,
            'partner_id': (self.sale_order_id.partner_shipping_id or self.partner_id).id,
        }

        wh = self.env['stock.warehouse'].with_context(
            skip_construction_rules=True
        ).create(values)

        self.warehouse_id = wh.id
        self.name = "[%s] %s" % (wh.code, self.name)

        self._after_create_logistic_warehouse(wh)

        wh.create_rules()


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    is_construction_site = fields.Boolean("Is Construction Site")
    project_id = fields.Many2one("project.project", "Construction Site")
    code = fields.Char(size=None)

    def unlink(self):
        if any(self.mapped("is_construction_site")) and any(self.mapped('project_id')):
            raise UserError(
                _("Cannot delete construction warehouse\n Project linked %s")
                % self.mapped('project_id.name')
            )
        return super(StockWarehouse, self).unlink()

    @api.model_create_multi
    def create(self, values):
        sites = all(vals.get('is_construction_site') for vals in values)
        whs = super(StockWarehouse, self.with_context(construction_site_partner=sites)).create(values)
        whs = whs.with_env(self.env)
        for wh in whs:
            if wh.is_construction_site and not self.env.context.get('skip_construction_rules'):
                wh.create_rules()
        return whs

    def _update_partner_data(self, partner_id, company_id):
        # the partner of a site warehouse is the client, not a company of the group:
        # Odoo would move his customer and vendor locations to the transit location
        if self.env.context.get('construction_site_partner') or (self and all(self.mapped('is_construction_site'))):
            return
        return super()._update_partner_data(partner_id, company_id)

    def _get_consume_route_values(self):
        return {
            'name': "%s: Consume" % self.name,
            'product_categ_selectable': True,
            'product_selectable': False,
            'warehouse_selectable': True,
            'warehouse_ids': [(6, 0, self.ids)],
            'rule_ids': [(0, 0, {
                'name': "%s -> %s" % (
                    self.lot_stock_id.name,
                    self.project_id.consume_loc_id.name
                ),
                'action': 'pull',
                'picking_type_id': self.project_id.consume_type_id.id,
                'location_src_id': self.lot_stock_id.id,
                'location_dest_id': self.project_id.consume_loc_id.id,
                'procure_method': 'make_to_stock',
                'location_dest_from_rule': True,
                'warehouse_id': self.id,
            })]
        }

    def create_rules(self):
        consume_route_values = self._get_consume_route_values()
        self.env['stock.route'].create(consume_route_values)
        if self.project_id:
            transit = self.company_id.internal_transit_location_id or self.env['stock.location'].search(
                [('usage', '=', 'transit')], limit=1
            )
            spl_wh = self.project_id.supply_warehouse_id
            if not transit:
                raise UserError(_("No inter-transit location"))
            self.env['stock.route'].create({
                'name': "%s: Retur la %s" % (self.name, spl_wh.name),
                'product_categ_selectable': True,
                'product_selectable': False,
                'warehouse_selectable': True,
                'warehouse_ids': [(6, 0, self.ids)],
                'rule_ids': [(0, 0, {
                    'name': "%s -> %s" % (self.lot_stock_id.display_name, "Transit"),
                    'action': 'pull',
                    'picking_type_id': self.int_type_id.id,
                    'location_src_id': self.lot_stock_id.id,
                    'location_dest_id': spl_wh.lot_stock_id.id,
                    'procure_method': 'make_to_stock',
                    'location_dest_from_rule': True,
                    'warehouse_id': spl_wh.id,
                    'auto': 'manual',
                })]
            })