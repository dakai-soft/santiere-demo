# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Liniile de cash flow ale subcontractărilor primeau data zilei la fiecare
creare sau modificare a resursei. Primesc data sarcinii (începutul
planificat, altfel termenul): subcontractarea nu are dată proprie.
Se ating doar liniile legate de resurse, deci nu și cele manuale sau de venit;
o rulare repetată nu mai găsește nimic de corectat.
Rulează la final (end), cu toate modulele încărcate: cu notificările de cash
flow instalate, liniile mutate în viitor își pierd activitatea făcută pentru
ziua modificării (``_release_cashflow_notifications``).
"""
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    resources = env["project.task.subcontracting"].search([("budget_line_id", "!=", False)])
    _logger.info("construction_site_subcontracting: %s linii de cash flow redatate", resources._fix_budget_line_dates())
