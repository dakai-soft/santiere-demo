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
    _description = "Settlement Line (Value per Task)"
    _order = "sequence, id"

    decont_id = fields.Many2one(
        "project.site.invoice", string="Settlement", required=True,
        ondelete="cascade", index=True,
    )
    sequence = fields.Integer(default=10)
    task_id = fields.Many2one("project.task", string="Task", required=True)
    product_id = fields.Many2one(
        "product.product", string="Article",
        help="Article/product that determines the VAT rate of the invoice "
             "line (e.g. works with 11% vs 21% VAT). Defaults from the work "
             "statement, editable.",
    )
    name = fields.Char(string="Description")
    statement_amount = fields.Monetary(
        string="Statement Amount", readonly=True, currency_field="currency_id",
        help="Amount executed in the period on this task, taken from the "
             "work statement (reference, read-only).",
    )
    amount = fields.Monetary(
        string="Settled Amount", currency_field="currency_id",
        help="Amount actually settled/invoiced on the task. Defaults from "
             "the statement, but can be edited manually (rounding, partial "
             "settlement).",
    )
    diff = fields.Monetary(
        string="Difference", compute="_compute_diff", store=True,
        currency_field="currency_id",
        help="Settled amount − statement amount. Non-zero = the settlement "
             "intentionally deviates from the statement.",
    )
    currency_id = fields.Many2one(
        "res.currency", related="decont_id.statement_id.currency_id",
        readonly=True,
    )

    @api.depends("amount", "statement_amount")
    def _compute_diff(self):
        for line in self:
            line.diff = line.amount - line.statement_amount
