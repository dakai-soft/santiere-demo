from odoo import models, fields

from .project_budget_line import cashflow_categories


class ProductCategory(models.Model):
    _inherit = 'product.category'

    cashflow_category = fields.Selection(
        selection=cashflow_categories, string='Cash Flow Category',
        help="The cash flow category of the products in this category. It takes "
             "precedence over the account of the invoice line; when empty, the "
             "parent category is used.")

    def action_recompute_cashflow_category(self):
        """Aplică maparea pe liniile contabile existente ale produselor din
        categorii și din subcategoriile lor."""
        return self.env['account.move.line']._action_recompute_cashflow_category(
            [('product_id.categ_id', 'child_of', self.ids)])
