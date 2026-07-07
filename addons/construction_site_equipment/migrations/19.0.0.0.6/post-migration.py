# Populate the company-currency (RON) equipment costs on existing records.
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

TARGETS = [
    ('project.task.equipment', ['hour_cost_company', 'planned_cost_company', 'effective_cost_company']),
    ('project.task', ['equipment_planned_cost_company', 'equipment_cost_company',
                      'task_cost_company', 'cost_company', 'profit_company']),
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
