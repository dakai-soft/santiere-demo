# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Sfârșitul garanției și numele închiderilor, calculate din nou: depindeau de câmpurile
greșite (`warranty_end_date` doar de numele proiectului, `name` de nimic)."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    closings = env["construction.site.closing"].with_context(active_test=False).search([])
    for fname in ("warranty_end_date", "name"):
        env.add_to_compute(closings._fields[fname], closings)
    closings.flush_recordset()
