from odoo import api, models, fields

from .project_budget_line import cashflow_categories


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    # Stocat pe linie, nu dedus în raport: excepțiile se corectează pe factură,
    # unde se vede și de ce o sumă a ajuns într-o categorie.
    cashflow_category = fields.Selection(
        selection=cashflow_categories, string='Cash Flow Category',
        compute='_compute_cashflow_category', store=True, readonly=False,
        help="The category of this line in the project cash flow report. Filled "
             "in from the document behind the line, the product category or the "
             "account; it can be corrected by hand.")
    # Corecția manuală nu se mai recalculează.
    cashflow_category_manual = fields.Boolean(copy=False)

    # Fără ierarhia categoriei/contului în depends: o mapare schimbată ar
    # recalcula sincron tot istoricul. Liniile existente se recalculează
    # explicit (`action_recompute_cashflow_category` pe cont / categorie).
    @api.depends('display_type', 'product_id', 'account_id')
    def _compute_cashflow_category(self):
        """Produsul, apoi contul; corecția manuală rămâne.

        Modulele care leagă linia de un document cu categorie proprie (decontul
        de subcontractor, referatul de materiale) suprascriu metoda și scriu
        categoria lor după `super()`: legătura explicită bate maparea. Și ele
        trebuie să sară peste liniile cu `cashflow_category_manual`.
        """
        for line in self.filtered(lambda l: not l.cashflow_category_manual):
            line.cashflow_category = (
                line._cashflow_category_from_product_or_account()
                if line.display_type == 'product' else False)

    def _cashflow_category_from_product_or_account(self):
        """Categoria cea mai apropiată din ierarhia produsului, altfel a contului."""
        self.ensure_one()
        categ = self.product_id.categ_id
        while categ and not categ.cashflow_category:
            categ = categ.parent_id
        return categ.cashflow_category or self.account_id.cashflow_category or False

    @api.model_create_multi
    def create(self, vals_list):
        # Clientul web trimite la creare și valoarea calculată: doar o valoare
        # diferită de cea calculată e o corecție manuală.
        vals_list = [dict(vals) for vals in vals_list]
        given = {
            index: vals.pop('cashflow_category')
            for index, vals in enumerate(vals_list)
            if 'cashflow_category' in vals and 'cashflow_category_manual' not in vals
        }
        lines = super().create(vals_list)
        for index, category in given.items():
            lines[index]._write_cashflow_category(category)
        return lines

    def write(self, vals):
        if 'cashflow_category' not in vals or 'cashflow_category_manual' in vals:
            return super().write(vals)
        vals = dict(vals)
        category = vals.pop('cashflow_category')
        res = super().write(vals)
        self._write_cashflow_category(category)
        return res

    def _write_cashflow_category(self, category):
        """Scrie `category` ca o corecție manuală, doar pe liniile unde diferă
        de valoarea curentă (calculată după celelalte valori scrise)."""
        changed = self.filtered(lambda l: l.cashflow_category != (category or False))
        if changed:
            super(AccountMoveLine, changed).write({
                'cashflow_category': category, 'cashflow_category_manual': True})

    @api.model
    def _recompute_cashflow_category(self, domain, batch_size=1000):
        """Recalculează categoria liniilor nemanuale din `domain`, în loturi.

        Întoarce numărul liniilor recalculate.
        """
        lines = self.search(domain + [('cashflow_category_manual', '=', False)], order='id')
        field = self._fields['cashflow_category']
        for start in range(0, len(lines), batch_size):
            batch = lines[start:start + batch_size]
            self.env.add_to_compute(field, batch)
            batch.flush_recordset(['cashflow_category'])
            batch.invalidate_recordset()
        return len(lines)

    @api.model
    def _action_recompute_cashflow_category(self, domain):
        count = self._recompute_cashflow_category(domain)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': self.env._("%s journal item(s) recomputed.", count),
            },
        }
