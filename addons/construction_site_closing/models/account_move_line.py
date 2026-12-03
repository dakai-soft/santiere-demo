# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command, _, fields, models
from odoo.tools import float_compare


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    site_reinvoice_line_id = fields.Many2one(
        "sale.order.line", string="Re-invoiced On", copy=False, readonly=True,
        index="btree_not_null", ondelete="set null",
        help="Sale line on which this cost was re-invoiced. It survives a reset to draft, so the "
             "re-invoicing is kept once the construction site is closed or in warranty.",
    )
    site_reinvoice_qty = fields.Float(
        "Re-invoiced Quantity", copy=False, readonly=True, digits="Product Unit",
        help="Quantity re-invoiced, in the unit of the sale line.",
    )

    def _sale_create_reinvoice_sale_line(self):
        # Refacturarea unei cheltuieli adaugă o vânzare pe comandă. Pe un șantier blocat
        # cheltuiala rămâne doar cost: factura de furnizor se postează, fără vânzare nouă.
        # Filtrul stă aici, nu în `_sale_determine_order`: toate extensiile acestei metode
        # cheamă `super()` (`project_sale_expense` nu o face pe `_sale_determine_order`).
        mapping = self._sale_determine_order()
        locked = self.browse()
        relinked = {}
        for line in self:
            order = mapping.get(line.id)
            if not order:
                continue
            sites = order._get_reinvoice_locked_sites(line.product_id, line.analytic_distribution)
            if not sites:
                continue
            locked |= line
            if line._can_keep_site_reinvoice(order):
                relinked[line.id] = line._keep_site_reinvoice()
            else:
                line.move_id.message_post(body=_(
                    "%(line)s was not re-invoiced on %(order)s: construction site %(sites)s is closed or in warranty.",
                    line=line.name or line.product_id.display_name, order=order.name,
                    sites=", ".join(sites.mapped("display_name")),
                ), subtype_xmlid="mail.mt_note")
        result = super(AccountMoveLine, self - locked)._sale_create_reinvoice_sale_line()
        for line in self.browse(list(result)):
            sale_line = result[line.id]
            line.write({
                "site_reinvoice_line_id": sale_line.id,
                "site_reinvoice_qty": line._site_reinvoice_qty(sale_line),
            })
        result.update(relinked)
        return result

    def _site_reinvoice_qty(self, sale_line):
        """Cantitatea liniei, în unitatea liniei de vânzare (o altă unitate a produsului ar
        schimba cantitatea livrată)."""
        self.ensure_one()
        if not self.product_uom_id:
            return self.quantity
        return self.product_uom_id._compute_quantity(self.quantity, sale_line.product_uom_id, round=False)

    def _can_keep_site_reinvoice(self, order):
        """Refacturarea făcută cât șantierul era deschis rămâne după *Resetează în ciornă* sau
        după modificarea analiticului: aceeași linie de vânzare și același produs, cel mult
        aceeași cantitate."""
        self.ensure_one()
        previous = self.site_reinvoice_line_id
        return (
            bool(previous) and previous.order_id == order and previous.product_id == self.product_id
            and float_compare(
                self._site_reinvoice_qty(previous), self.site_reinvoice_qty,
                precision_digits=self.env["decimal.precision"].precision_get("Product Unit"),
            ) <= 0
        )

    def _keep_site_reinvoice(self):
        self.ensure_one()
        sale_line = self.site_reinvoice_line_id
        if "expense_ids" not in sale_line._fields or not self.expense_id:
            return sale_line
        # `sale_expense` golește linia la resetarea în ciornă (Odoo ar crea una nouă): se repun
        # cheltuiala și, pe o comandă neblocată, cantitatea. Fără resetare, linia rămâne cum e.
        if self.expense_id not in sale_line.sudo().expense_ids:
            vals = {"expense_ids": [Command.link(self.expense_id.id)]}
            if not sale_line.order_id.locked:
                vals["product_uom_qty"] = self._site_reinvoice_qty(sale_line)
            sale_line.sudo().write(vals)
        return sale_line
