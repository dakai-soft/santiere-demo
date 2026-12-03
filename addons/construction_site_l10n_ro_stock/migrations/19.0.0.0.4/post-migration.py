# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """The internal use stock created by construction_site gets its Romanian accounts."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["stock.warehouse"].search([("internal_use_location_id", "!=", False)])._l10n_ro_setup_internal_use()
