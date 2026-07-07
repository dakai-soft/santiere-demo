# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

import logging

_logger = logging.getLogger(__name__)


def post_init_hook(env):
    """Backfill the new ``settlement_type`` on existing settlement/invoicing
    records (``project.site.invoice``).

    Adding the stored ``settlement_type`` column to an in-use model would
    leave pre-existing rows NULL; every historical settlement is a customer
    (income) one, so we explicitly stamp them ``client`` to keep the direction
    field consistent and the supplier extension safe.
    """
    rows = env["project.site.invoice"].with_context(active_test=False).search([
        ("settlement_type", "=", False),
    ])
    if rows:
        rows.write({"settlement_type": "client"})
        _logger.info(
            "construction_site_work_statement: backfilled settlement_type="
            "'client' on %s existing project.site.invoice record(s).",
            len(rows),
        )
