# Recompute subcontracting effective costs (and the task roll-up) so existing
# records pick up the currency-uniformization fix: the purchase-order unit
# price (e.g. RON) is converted to the project currency.
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

TARGETS = [
    ('project.task.subcontracting', ['planned_cost', 'effective_cost']),
    ('project.task', [
        'subcontracting_planned_cost', 'subcontracting_cost',
        'task_cost', 'cost', 'profit',
    ]),
]


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for model_name, field_names in TARGETS:
        if model_name not in env:
            continue
        model = env[model_name]
        records = model.with_context(active_test=False).search([])
        if not records:
            continue
        for fname in field_names:
            field = model._fields.get(fname)
            if field is not None and field.store and field.compute:
                env.add_to_compute(field, records)
        _logger.info(
            "construction_site_subcontracting: recomputing costs on %s %s record(s)",
            len(records), model_name,
        )
    env.flush_all()
