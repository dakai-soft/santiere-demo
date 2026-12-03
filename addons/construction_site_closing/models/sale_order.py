# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


def _distribution_accounts(distributions):
    """Conturile analitice ale distribuțiilor (cheile pot fi „id1,id2”)."""
    return {
        int(account_id)
        for distribution in distributions
        for key in (distribution or {})
        for account_id in key.split(',')
    }


class SaleOrder(models.Model):
    """Nicio vânzare pe un șantier închis, arhivat sau în garanție.

    Comanda atinge șantierul prin câmpul Proiect, prin analiticul liniilor sau prin
    proiectul produsului (sarcina creată la confirmare). Se verifică la salvare și la
    confirmare (ciornele făcute înaintea închiderii).
    """
    _inherit = "sale.order"

    project_id = fields.Many2one(
        domain="[('allow_billable', '=', True), ('is_template', '=', False), ('site_sales_locked', '=', False)]",
    )

    def _get_sales_locked_sites(self):
        """Șantierele blocate pe care le atinge comanda."""
        lines = self.order_line._filtered_site_sale_lines()
        return self._get_sales_locked_sites_for(lines.product_id, lines.mapped('analytic_distribution'))

    def _get_sales_locked_sites_for(self, products, distributions):
        """Șantierele blocate atinse de o vânzare pe comandă: proiectul comenzii, proiectul
        produselor (sarcini într-un proiect existent) și conturile distribuțiilor analitice."""
        self.ensure_one()
        sites = (self.project_id | products.project_id).sudo().filtered('site_sales_locked')
        account_ids = _distribution_accounts(distributions)
        if account_ids:
            sites |= self.env['project.project']._get_sales_locked_sites_of_accounts(account_ids)
        return sites

    def _get_reinvoice_locked_sites(self, product, distribution):
        """Șantierele blocate atinse de o refacturare pe comandă (o linie `is_expense`)."""
        self.ensure_one()
        sites = self._get_sales_locked_sites_for(product, [distribution])
        if sites or self.project_id:
            return sites
        # Fără Proiect, comanda e a șantierelor liniilor ei. Un cost pe contul unui proiect deschis
        # al liniilor (nu un cont oarecare, de exemplu de departament) se refacturează; altfel
        # decid șantierele comenzii.
        lines = self.order_line._filtered_site_sale_lines()
        shared = _distribution_accounts([distribution]) & _distribution_accounts(lines.mapped('analytic_distribution'))
        if shared and self.env['project.project'].sudo().search_count(
            [('account_id', 'in', list(shared)), ('site_sales_locked', '=', False)], limit=1,
        ):
            return sites
        return self._get_sales_locked_sites()

    def _check_site_sales_lock(self):
        for order in self:
            order._raise_site_sales_lock(order._get_sales_locked_sites())

    @api.model
    def _raise_site_sales_lock(self, sites):
        if sites:
            raise ValidationError(_(
                "No sale can be added to construction site %(sites)s: it is closed or in warranty.",
                sites=", ".join(sites.mapped('display_name')),
            ))

    @api.constrains('project_id')
    def _constrains_site_sales_lock(self):
        self._check_site_sales_lock()

    def action_confirm(self):
        self._check_site_sales_lock()
        for order in self:
            # o linie de refacturare fără cost în spate (copiată dintr-o comandă) e o vânzare nouă
            for line in order.order_line.filtered(lambda line: line.is_expense and not line.analytic_line_ids):
                order._raise_site_sales_lock(order._get_reinvoice_locked_sites(line.product_id, line.analytic_distribution))
        return super().action_confirm()


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _filtered_site_sale_lines(self):
        # Liniile care leagă comanda de șantier. Avansul ține de o vânzare deja confirmată;
        # refacturarea se verifică doar pe ea însăși (`_constrains_site_sales_lock`), ca o
        # refacturare veche pe alt șantier să nu oprească facturile de furnizor ale comenzii.
        return self.filtered(lambda line: not (line.display_type or line.is_downpayment or line.is_expense))

    @api.constrains('analytic_distribution', 'product_id')
    def _constrains_site_sales_lock(self):
        self._filtered_site_sale_lines().order_id._check_site_sales_lock()
        # Aceeași regulă ca la refacturare (`account.move.line._sale_create_reinvoice_sale_line`):
        # comanda nu primește linia, iar factura de furnizor se postează.
        for line in self.filtered('is_expense'):
            order = line.order_id
            order._raise_site_sales_lock(order._get_reinvoice_locked_sites(line.product_id, line.analytic_distribution))
