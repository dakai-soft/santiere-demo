from odoo import models
import logging

_logger = logging.getLogger(__name__)

class StockRule(models.Model):
    _inherit = "stock.rule"

    def _skip_procurement(self, procurement):
        product = procurement.product_id
        if product.type == "service" and self.env.context.get("procure_services"):
            if product.uom_id.is_zero(procurement.product_qty):
                return True
            rule = self._get_rule(product, procurement.location_id, procurement.values)
            _logger.error(f"_skip_procurement RULE ACTION {rule.action} condition {rule.action != "buy"}")
            return rule.action != "buy"
        return super()._skip_procurement(procurement)