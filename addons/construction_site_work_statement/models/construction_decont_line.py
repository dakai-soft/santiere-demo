# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models


class ConstructionDecontLine(models.Model):
    """Editable per-task settled value on a decont (``project.site.invoice``).

    Prefilled from the work statement's executed amount per task, but the
    ``amount`` is freely editable: the decont value is intentionally allowed
    to diverge from the statement (rounding, a manually keyed settled amount,
    partial settlement). ``statement_amount`` keeps the original situație
    value so the divergence stays visible and reconcilable — the two are
    conceptually 1:1 but not forced to be equal.
    """

    _name = "construction.decont.line"
    _description = "Linie Decont (valoare pe sarcină)"
    _order = "sequence, id"

    decont_id = fields.Many2one(
        "project.site.invoice", string="Decont", required=True,
        ondelete="cascade", index=True,
    )
    sequence = fields.Integer(default=10)
    task_id = fields.Many2one("project.task", string="Sarcină", required=True)
    product_id = fields.Many2one(
        "product.product", string="Articol",
        help="Articolul/produsul care determină cota de TVA a liniei de "
             "factură (ex. execuții cu TVA 11% vs 21%). Prestabilit din "
             "situația de lucrări, editabil.",
    )
    name = fields.Char(string="Descriere")
    statement_amount = fields.Monetary(
        string="Valoare Situație", readonly=True, currency_field="currency_id",
        help="Valoarea executată în perioadă pe această sarcină, preluată din "
             "situația de lucrări (referință, needitabilă).",
    )
    amount = fields.Monetary(
        string="Valoare Decontată", currency_field="currency_id",
        help="Valoarea efectiv decontată/facturată pe sarcină. Prestabilită "
             "din situație, dar editabilă manual (rotunjiri, decontare "
             "parțială).",
    )
    diff = fields.Monetary(
        string="Diferență", compute="_compute_diff", store=True,
        currency_field="currency_id",
        help="Valoare decontată − valoare situație. Diferit de 0 = decontul "
             "deviază intenționat de la situație.",
    )
    currency_id = fields.Many2one(
        "res.currency", related="decont_id.statement_id.currency_id",
        readonly=True,
    )

    @api.depends("amount", "statement_amount")
    def _compute_diff(self):
        for line in self:
            line.diff = line.amount - line.statement_amount
