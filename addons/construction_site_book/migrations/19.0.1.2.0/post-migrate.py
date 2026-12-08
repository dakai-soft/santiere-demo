# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """The existing books get their chapter headings, in the order of the chapters."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["construction.book"].with_context(active_test=False).search([])._sync_chapters()
