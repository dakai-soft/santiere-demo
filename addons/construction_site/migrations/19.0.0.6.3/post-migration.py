# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Venitul realizat al sarcinilor care au note de credit: înainte de 19.0.0.6.3 nota de
credit se aduna ca venit pozitiv. Se recalculează doar sarcinile principale cu linii de
venit pe note de credit sau pe facturi de furnizor postate (subsarcinile urmează)."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"active_test": False})
    lines = env["account.move.line"].search([
        ("task_id", "!=", False),
        ("parent_state", "=", "posted"),
        ("account_id.account_type", "=", "income"),
        ("move_id.move_type", "in", ("out_refund", "in_invoice", "in_receipt")),
    ])
    tasks = lines.task_id
    tasks |= env["project.task"].search([("id", "child_of", tasks.ids)])
    for field in ("revenue", "revenue_company"):
        env.add_to_compute(tasks._fields[field], tasks)
    env.flush_all()
