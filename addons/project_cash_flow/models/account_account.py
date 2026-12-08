from odoo import models, fields

from .project_budget_line import cashflow_categories


class AccountAccount(models.Model):
    _inherit = 'account.account'

    cashflow_category = fields.Selection(
        selection=cashflow_categories, string='Cash Flow Category',
        help="The cash flow category of the amounts booked on this account, "
             "unless the product of the invoice line gives another one. "
             "E.g. rentals → Equipment, third-party services → Subcontractors.")

    def action_recompute_cashflow_category(self):
        """Aplică maparea pe liniile contabile existente ale conturilor."""
        return self.env['account.move.line']._action_recompute_cashflow_category(
            [('account_id', 'in', self.ids)])

