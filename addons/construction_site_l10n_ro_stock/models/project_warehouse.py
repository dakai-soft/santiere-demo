from odoo import fields, models, _
import logging


class Project(models.Model):
    _inherit = "project.project"

    consume_loc_id = fields.Many2one(
        "stock.location",
        string=_("Consume Location"),
        related="warehouse_id.l10n_ro_wh_consume_loc_id",
        store=True,
    )
    consume_type_id = fields.Many2one(
        "stock.picking.type",
        string=_("Consume Type"),
        related="warehouse_id.l10n_ro_consume_type_id",
        store=True,
    )

    def _after_create_logistic_warehouse(self, wh):
        consume_loc_vals = {
            'name': '%s - Consume' % wh.name,
            'location_id': wh.view_location_id.id,
            'usage': 'production',
        }

        loc_fields = self.env['stock.location'].fields_get()

        if 'l10n_ro_accounting_location' in loc_fields:
            consume_loc_vals['l10n_ro_accounting_location'] = True

        consume_loc = self.env['stock.location'].create(consume_loc_vals)

        if 'l10n_ro_accounting_location_id' in loc_fields:
            if self.category_id and self.category_id.l10n_ro_accounting_location_id:
                consume_loc.l10n_ro_accounting_location_id = (
                    self.category_id.l10n_ro_accounting_location_id.id
                )

        wh.l10n_ro_wh_consume_loc_id = consume_loc.id

        super()._after_create_logistic_warehouse(wh)

    def createLogistic(self):
        super().createLogistic()


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    l10n_ro_wh_consume_loc_id = fields.Many2one(
        "stock.location",
        string=_("Consume Location (RO)"),
        store=True,
    )

    def _get_consume_route_values(self):
        if not self.l10n_ro_wh_consume_loc_id:
            from odoo.exceptions import UserError
            raise UserError(
                _("Consume Location (l10n_ro) not configured on warehouse '%s'.\n"
                  "Please regenerate the warehouse or set it manually.") % self.name
            )
        if not self.l10n_ro_consume_type_id:
            from odoo.exceptions import UserError
            raise UserError(
                _("Consume Picking Type (l10n_ro) not found on warehouse '%s'.\n"
                  "Ensure l10n_ro_stock is properly installed.") % self.name
            )

        return {
            'name': "%s: Consume" % self.name,
            'product_categ_selectable': True,
            'product_selectable': True,
            'warehouse_selectable': True,
            'warehouse_ids': [(6, 0, self.ids)],
            'rule_ids': [(0, 0, {
                'name': "%s -> %s" % (
                    self.lot_stock_id.name,
                    self.l10n_ro_wh_consume_loc_id.name,
                ),
                'action': 'pull',
                'picking_type_id': self.l10n_ro_consume_type_id.id,
                'location_src_id': self.lot_stock_id.id,
                'location_dest_id': self.l10n_ro_wh_consume_loc_id.id,
                'procure_method': 'make_to_stock',
                'location_dest_from_rule': True,
                'warehouse_id': self.id,
            })]
        }
