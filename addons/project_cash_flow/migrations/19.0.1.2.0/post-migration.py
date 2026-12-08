# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Costul planificat al sarcinilor, după sumele făcute pozitive în pre-migrare."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    tasks = env['project.task'].with_context(active_test=False).search([
        ('budget_line_ids', '!=', False),
    ])
    env.add_to_compute(tasks._fields['total_planned_cost'], tasks)
    tasks.flush_recordset(['total_planned_cost'])
