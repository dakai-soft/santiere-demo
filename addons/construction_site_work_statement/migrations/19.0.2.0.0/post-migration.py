# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """When upgrading to the decont-enabled version, stamp every existing
    settlement/invoicing record (project.site.invoice) as a ``client``
    (income) decont so the newly introduced direction field is never NULL.

    Idempotent and safe: only NULL rows are touched. Guarded so it is a no-op
    if the column is not present yet.
    """
    if not version:
        return
    cr.execute(
        """
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'project_site_invoice'
          AND column_name = 'settlement_type'
        """
    )
    if not cr.fetchone():
        return
    cr.execute(
        """
        UPDATE project_site_invoice
        SET settlement_type = 'client'
        WHERE settlement_type IS NULL
        """
    )
    _logger.info(
        "construction_site_work_statement: migration set settlement_type="
        "'client' on %s legacy project.site.invoice row(s).", cr.rowcount,
    )
