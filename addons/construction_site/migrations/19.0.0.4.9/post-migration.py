# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""NAI-130: proiectele existente primesc moneda curenta in currency_history.

Proiectele noi isi scriu istoricul la creare; cele de dinaintea NAI-130 il au
gol. Prima intrare este moneda de la creare, datata cu create_date, ca in
_apply_currency_change. Se completeaza doar istoricul gol, deci rularea
repetata nu schimba nimic.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE project_project p
           SET currency_history = jsonb_build_array(jsonb_build_object(
                   'currency_id', c.id,
                   'currency_name', c.name,
                   'changed_at', to_char(
                       COALESCE(p.create_date, now() AT TIME ZONE 'UTC'),
                       'YYYY-MM-DD"T"HH24:MI:SS')))
          FROM res_currency c
         WHERE c.id = p.currency_id
           AND (p.currency_history IS NULL OR p.currency_history = '[]'::jsonb)
    """)
    _logger.info("construction_site: currency_history initialized on %s project(s)", cr.rowcount)
