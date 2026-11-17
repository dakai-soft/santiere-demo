# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Sumele în moneda proiectului.

1. Linia de venit creată de modul pentru un jalon păstra subtotalul întreg
   al liniei de vânzare, în moneda comenzii. Dacă e neatinsă (prima linie de
   venit a jalonului, cu suma egală cu subtotalul), primește suma corectă:
   cota jalonului, convertită în moneda proiectului. Celelalte jaloane de
   corectat (linii editate sau linie de vânzare legată ulterior) nu se
   ating; se listează în log, pentru verificare manuală.
2. `invoiced_revenue` / `invoiced_expense` se recalculează cu noua regulă.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})

    lines = env['project.cashflow.budget.line'].search([
        ('type', '=', 'income'),
        ('milestone_id.sale_line_id', '!=', False),
    ], order='id')
    fixed, to_review = 0, []
    for milestone, milestone_lines in lines.grouped('milestone_id').items():
        subtotal = milestone.sale_line_id.price_subtotal
        amount = milestone._get_cashflow_amount()
        currency = milestone.project_id.currency_id
        if not currency.compare_amounts(subtotal, amount):
            continue  # suma veche era deja corectă
        line = milestone_lines[0]
        if not currency.compare_amounts(line.amount, subtotal):
            line.amount = amount
            fixed += 1
        elif currency.compare_amounts(line.amount, amount):
            to_review.append(milestone.id)
    _logger.info(
        "project_cash_flow: %d milestone income line(s) set to the milestone "
        "share in the project currency", fixed)
    if to_review:
        _logger.warning(
            "project_cash_flow: milestones %s have an income line edited by "
            "hand or a sale line linked later; their amount was not set to the "
            "milestone share in the project currency, review them manually",
            to_review)

    env['project.project']._cron_refresh_invoiced_amounts()
