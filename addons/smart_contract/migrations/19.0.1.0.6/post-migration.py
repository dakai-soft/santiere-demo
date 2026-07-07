# -*- coding: utf-8 -*-
"""Post-migration: convert legacy ``${...}`` parser syntax stored in
``smart_contract_element.text`` to the new declarative ``sc-var`` span format.

Also collects every method name referenced by legacy ``contract....()`` calls
and appends them to the ``smart_contract.parser.method_allowlist`` system
parameter, so existing method-based variables keep resolving after migration.

The actual text conversion lives in the dependency-free helper
``smart_contract.tools.legacy_migration`` (unit-tested without Odoo).
"""
import logging

from odoo.addons.smart_contract.tools.legacy_migration import convert_legacy_text

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        # Fresh install: nothing to migrate.
        return

    cr.execute(
        "SELECT id, text FROM smart_contract_element "
        "WHERE text IS NOT NULL AND text LIKE %s",
        ('%${%',))
    rows = cr.fetchall()

    changed = 0
    all_methods = set()
    for elem_id, text in rows:
        new_text, methods = convert_legacy_text(text)
        if methods:
            all_methods.update(methods)
        if new_text != text:
            cr.execute(
                "UPDATE smart_contract_element SET text = %s WHERE id = %s",
                (new_text, elem_id))
            changed += 1

    _logger.info(
        "smart_contract legacy parser migration: scanned %d element(s), "
        "converted %d, collected %d method name(s)",
        len(rows), changed, len(all_methods))

    if all_methods:
        cr.execute(
            "SELECT value FROM ir_config_parameter WHERE key = %s",
            ('smart_contract.parser.method_allowlist',))
        row = cr.fetchone()
        existing_csv = (row[0] if row else '') or ''
        existing = [m.strip() for m in existing_csv.split(',') if m.strip()]
        merged = list(existing)
        for m in sorted(all_methods):
            if m not in merged:
                merged.append(m)
        new_csv = ','.join(merged)

        if row:
            cr.execute(
                "UPDATE ir_config_parameter SET value = %s WHERE key = %s",
                (new_csv, 'smart_contract.parser.method_allowlist'))
        else:
            cr.execute(
                "INSERT INTO ir_config_parameter (key, value) VALUES (%s, %s)",
                ('smart_contract.parser.method_allowlist', new_csv))
        _logger.info(
            "smart_contract method allowlist updated: %s -> %s",
            existing_csv, new_csv)
