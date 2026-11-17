# Odoo 19 takes the destination of a pulled move from the operation type
# unless the rule says otherwise: the consume and return rules of the existing
# sites sent the goods to the generic location of the operation type instead
# of the site consume location / supply warehouse. Fix the rules, then
# recompute the received quantities and material costs, which counted the
# internal steps of multi-step receptions and ignored the returns.
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    sites = env["stock.warehouse"].with_context(active_test=False).search(
        [("is_construction_site", "=", True)]
    )
    projects = sites.project_id
    destinations = projects.consume_loc_id | projects.supply_warehouse_id.lot_stock_id
    rules = env["stock.rule"].with_context(active_test=False).search([
        ("location_dest_from_rule", "=", False),
        ("location_src_id", "in", sites.lot_stock_id.ids),
        ("location_dest_id", "in", destinations.ids),
    ])
    rules.location_dest_from_rule = True
    _logger.info("construction_site: %s consume/return rules fixed", len(rules))

    lines = env["project.task.product"].search([])
    for fname in ("stock_receive_ids", "received_qty", "material_cost", "material_cost_company"):
        env.add_to_compute(lines._fields[fname], lines)
    env.flush_all()
    _logger.info("construction_site: %s task product lines recomputed", len(lines))