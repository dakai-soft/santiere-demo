# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Existing site warehouses get their internal use stock."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["stock.warehouse"].search([("is_construction_site", "=", True)])._create_internal_use()
