# Recompute the stored cost/revenue figures so existing records pick up the
# currency-uniformization fix (all costs expressed in the project currency).
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

# model -> stored computed fields to recompute (in the project currency)
TARGETS = [
    ('project.task.product', [
        'material_planned_cost', 'material_cost', 'material_purchase_cost',
        'material_billed', 'price_total_consummed', 'price_total_invoiced',
    ]),
    ('project.task', [
        'material_planned_cost', 'material_cost', 'extra_cost',
        'task_cost', 'cost', 'task_planned_cost', 'planned_cost',
        'planned_revenue', 'revenue', 'profit',
    ]),
]


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    projects = env['project.project'].with_context(active_test=False).search([])
    company_currency = env.company.currency_id
    fixed = 0
    for project in projects:
        currency = project.sale_order_id.pricelist_id.currency_id
        if currency and currency != company_currency and project.currency_id == company_currency:
            project.currency_id = currency.id
            fixed += 1
    _logger.info(
        "construction_site: corrected currency_id on %s project(s)", fixed
    )

    for model_name, field_names in TARGETS:
        if model_name not in env:
            continue
        model = env[model_name]
        records = model.with_context(active_test=False).search([])
        if not records:
            continue
        marked = []
        for fname in field_names:
            field = model._fields.get(fname)
            if field is not None and field.store and field.compute:
                env.add_to_compute(field, records)
                marked.append(fname)
        _logger.info(
            "construction_site: recomputing %s on %s %s record(s)",
            marked, len(records), model_name,
        )
    env.flush_all()
    _logger.info(
        "construction_site: cost/revenue figures recomputed in the project currency"
    )