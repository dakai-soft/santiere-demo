# Populate the new company-currency (e.g. RON) profitability figures on
# existing records so the global profitability report can be aggregated.
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

TARGETS = [
    ('project.task.product', [
        'material_planned_cost_company', 'material_cost_company',
    ]),
    ('project.task', [
        'material_planned_cost_company', 'material_cost_company', 'extra_cost_company',
        'revenue_company', 'planned_revenue_company',
        'task_cost_company', 'cost_company',
        'task_planned_cost_company', 'planned_cost_company', 'profit_company',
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
    env.flush_all()
    _logger.info("construction_site: company-currency profitability figures recomputed")
