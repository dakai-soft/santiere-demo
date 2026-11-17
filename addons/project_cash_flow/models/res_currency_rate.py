# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ResCurrencyRate(models.Model):
    _inherit = 'res.currency.rate'

    # Cursul la data fiecărei linii analitice, în raportul de cash flow
    # (`project.cash.flow.report._rate_sql`): o citire din index, nu o sortare.
    _currency_company_name_idx = models.Index('(currency_id, company_id, name)')
