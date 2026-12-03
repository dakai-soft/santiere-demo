# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models
from odoo.exceptions import UserError


class ProjectSiteInvoice(models.Model):
    """Turn the existing construction_site settlement/invoicing model
    (``project.site.invoice`` — the "decont") into a document that is:

    * fed from a work statement (``construction.work.statement``), and
    * direction-aware, so it can later serve a supplier/cost decont
      (vendor bill) in addition to the client/income one, by adding a value
      to ``settlement_type`` and one branch per direction seam.

    Only the client (income) direction ships now; every direction-varying
    decision already goes through a seam (``_get_move_type``,
    ``_get_line_taxes``, ``_get_invoice_partner``, ``_get_currency``,
    ``_get_flow``), so enabling ``furnizor`` is additive.
    """

    _inherit = "project.site.invoice"

    settlement_type = fields.Selection(
        selection="_selection_settlement_type",
        string="Settlement Type", default="client", required=True,
    )
    statement_id = fields.Many2one(
        "construction.work.statement", string="Work Statement",
        ondelete="set null", copy=False,
        help="Work statement the settlement is generated from.",
    )
    deviz_id = fields.Many2one(
        "construction.deviz", related="statement_id.deviz_id", store=True,
        string="Estimate",
    )
    # Slot for the Romanian e-Factura / SPV pull flow used by cost deconts.
    # Unused by the client direction, declared now so the supplier extension
    # is purely additive.
    spv_invoice_id = fields.Many2one(
        "account.move", string="Associate SPV Invoice", copy=False,
        domain="[('move_type', 'in', ('in_invoice',)), ('state', '=', 'draft'),"
               " ('partner_id', '=', partner_id)]",
    )
    partner_id = fields.Many2one(
        "res.partner", string="Partner", related="project_id.partner_id",
        readonly=True,
    )
    # Editable per-task settled value, prefilled from the statement but freely
    # overridable (rounding / manual settled amount / partial settlement).
    decont_line_ids = fields.One2many(
        "construction.decont.line", "decont_id", string="Settlement Lines",
        copy=False,
    )
    amount_decont = fields.Monetary(
        string="Total Settled", compute="_compute_amount_decont",
        currency_field="currency_id",
    )
    amount_statement = fields.Monetary(
        string="Statement Total", compute="_compute_amount_decont",
        currency_field="currency_id",
    )
    amount_decont_diff = fields.Monetary(
        string="Settlement vs Statement Difference",
        compute="_compute_amount_decont", currency_field="currency_id",
        help="(Tolerated) difference between the settled amount and the work "
             "statement amount.",
    )
    currency_id = fields.Many2one(
        "res.currency", related="statement_id.currency_id", readonly=True,
    )

    @api.depends(
        "decont_line_ids.amount", "decont_line_ids.statement_amount",
    )
    def _compute_amount_decont(self):
        for rec in self:
            rec.amount_decont = sum(rec.decont_line_ids.mapped("amount"))
            rec.amount_statement = sum(
                rec.decont_line_ids.mapped("statement_amount")
            )
            rec.amount_decont_diff = rec.amount_decont - rec.amount_statement

    # ------------------------------------------------------------------
    # Direction taxonomy
    # ------------------------------------------------------------------
    @api.model
    def _selection_settlement_type(self):
        """Extensible direction list. A supplier bridge appends
        ``('furnizor', 'Supplier (Cost)')`` here."""
        return [("client", self.env._("Customer (Income)"))]

    def _income_types(self):
        return ("client",)

    def _cost_types(self):
        return ("furnizor", "subcontractor")

    def _is_income(self):
        self.ensure_one()
        return self.settlement_type in self._income_types()

    def _is_cost(self):
        self.ensure_one()
        return self.settlement_type in self._cost_types()

    # ------------------------------------------------------------------
    # Direction seams (override the client behaviour of the base model)
    # ------------------------------------------------------------------
    def _get_move_type(self):
        if self._is_cost():
            return "in_invoice"
        return "out_invoice"

    def _get_line_taxes(self, product=False):
        self.ensure_one()
        if self._is_cost():
            # Same rationale as the income seam: the product's supplier taxes
            # drive the VAT rate per article, company purchase tax is fallback.
            company = self.project_id.company_id or self.env.company
            taxes = self.env["account.tax"]
            if product:
                taxes = product.supplier_taxes_id.filtered(
                    lambda t: not t.company_id or t.company_id == company
                )
            if not taxes:
                taxes = company.account_purchase_tax_id
            return taxes.ids
        return super()._get_line_taxes(product=product)

    def _get_flow(self):
        """'generate' (push a new move) or 'associate' (link a pre-existing
        SPV/e-Factura bill). Client always generates."""
        return "associate" if (self._is_cost() and self.spv_invoice_id) else "generate"

    # ------------------------------------------------------------------
    # Line building from a work statement
    # ------------------------------------------------------------------
    invoicing_type = fields.Selection(
        selection_add=[("statement", "Work Statement")],
        ondelete={"statement": "set default"},
    )

    def _createInvLines(self):
        # ``statement`` is a distinct invoicing type, so the base and the
        # resource bridge builders (which only act on 'syntetic'/'detailed')
        # both no-op for it regardless of module load order; we then append
        # the per-task statement lines here.
        res = super()._createInvLines()
        if self.invoicing_type == "statement" and self.statement_id:
            res += self._statement_inv_lines()
        return res

    def _statement_line_product(self, line):
        """Product carried by a statement line, if any (materials and
        subcontracting resolve one; labor/equipment/transport do not)."""
        return line.product_id or False

    def _populate_decont_lines_from_statement(self):
        """(Re)build the editable decont lines from the statement, defaulting
        the settled ``amount`` to the executed period amount.

        Lines are grouped per (task, product): a task whose statement lines
        carry different articles — hence potentially different VAT rates
        (e.g. an 11% execution vs a 21% one) — yields one decont line per
        article, so the generated invoice line can derive the correct VAT
        from its product. Lines without a resolved product (labor, equipment,
        transport) collapse under an empty product and fall back to the
        project's ``invoice_product_id`` / company tax at invoicing time.
        The user may still edit both the settled amount and the product."""
        self.ensure_one()
        self.decont_line_ids.unlink()
        stmt = self.statement_id
        if not stmt:
            return
        # Preserve first-seen order; key on (task, product) so divergent VAT
        # articles on the same task are not lumped into a single line.
        grouped = {}
        order = []
        for line in stmt.line_ids:
            product = self._statement_line_product(line)
            key = (line.task_id.id, product.id if product else False)
            if key not in grouped:
                grouped[key] = {
                    "task": line.task_id, "product": product, "amount": 0.0,
                }
                order.append(key)
            # Bill the full executed article value: material + coupled
            # (normed) manoperă for the period.
            grouped[key]["amount"] += line.article_amount_period
        seq = 0
        vals = []
        for key in order:
            data = grouped[key]
            task = data["task"]
            product = data["product"]
            seq += 10
            label = self.env._("Statement %s - %s", stmt.name, task.name)
            if product:
                label = "%s (%s)" % (label, product.display_name)
            vals.append((0, 0, {
                "sequence": seq,
                "task_id": task.id,
                "product_id": product.id if product else False,
                "name": label,
                "statement_amount": data["amount"],
                "amount": data["amount"],
            }))
        self.decont_line_ids = vals

    def action_reset_decont_lines(self):
        """Discard manual edits and re-pull the values from the statement."""
        for rec in self:
            if rec.state != "draft":
                raise UserError(self.env._(
                    "Lines can only be reloaded before invoicing (Draft state)."
                ))
            rec._populate_decont_lines_from_statement()
        return True

    def _resolve_invoice_product(self, dline):
        """Product driving the VAT rate of a generated invoice line, most
        specific first: the article chosen on the decont line, then the
        task's sale product, then the project's default invoicing product
        (``invoice_product_id``). Returns an empty recordset when none is
        configured (the line then falls back to the company default tax)."""
        self.ensure_one()
        task = dline.task_id
        return (
            dline.product_id
            or (task.sale_line_id.product_id if task.sale_line_id else False)
            or self.project_id.invoice_product_id
            or self.env["product.product"]
        )

    def _statement_inv_lines(self):
        """One invoice line per editable decont line — using the (possibly
        manually adjusted / rounded) settled amount, not the raw statement
        value. The VAT rate is derived from the resolved product, so mixed
        11% / 21% construction executions are billed at the right rate."""
        self.ensure_one()
        values = []
        for dline in self.decont_line_ids:
            if not dline.amount:
                continue
            task = dline.task_id
            product = self._resolve_invoice_product(dline)
            uom = (
                product.uom_id
                or (task.sale_line_id.product_uom_id if task.sale_line_id else False)
                or self.project_id.sale_line_id.product_uom_id
            )
            values.append((0, 0, {
                "name": dline.name or (
                    self.env._("Statement %s - %s", self.statement_id.name, task.name)
                ),
                "price_unit": abs(dline.amount),
                "quantity": 1.0,
                "product_id": product.id if product else False,
                "product_uom_id": uom.id if uom else False,
                "tax_ids": [(6, 0, self._get_line_taxes(product))],
                "project_id": task.project_id.id,
                "task_id": task.id,
                "analytic_distribution": (
                    {self.project_id.analytic_account_id.id: 100}
                    if self.project_id.analytic_account_id else False
                ),
            }))
        return values
