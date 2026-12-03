# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from .resource_extractor import CATEGORY_SELECTION, CATEGORY_ORDER


class ConstructionWorkStatement(models.Model):
    _name = "construction.work.statement"
    _description = "Work Statement"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_to desc, id desc"

    name = fields.Char(
        string="Number", default="/", copy=False, readonly=True, index=True
    )
    project_id = fields.Many2one(
        "project.project", string="Project", required=True, ondelete="cascade",
        tracking=True,
    )
    deviz_id = fields.Many2one(
        "construction.deviz", string="Estimate", required=True, ondelete="restrict",
        domain="[('project_id', '=', project_id), ('state', '=', 'confirmed')]",
        tracking=True,
    )
    sequence_no = fields.Integer(
        string="Statement No.", default=1,
        help="Sequence number of the work statement within the estimate.",
    )
    previous_statement_id = fields.Many2one(
        "construction.work.statement", string="Previous Statement",
        ondelete="set null",
    )
    date_from = fields.Date(string="Period From", tracking=True)
    date_to = fields.Date(
        string="Period To", default=fields.Date.context_today, tracking=True
    )
    partner_id = fields.Many2one(
        "res.partner", string="Beneficiary", related="project_id.partner_id",
        store=True, readonly=True,
    )
    company_id = fields.Many2one(
        "res.company", related="project_id.company_id", store=True, readonly=True
    )
    currency_id = fields.Many2one(
        "res.currency", related="project_id.currency_id", store=True, readonly=True
    )
    note = fields.Html(string="Notes")

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("constructor", "Confirmed (Contractor)"),
            ("diriginte", "Verified (Site Supervisor)"),
            ("approved", "Approved (Beneficiary)"),
            ("cancel", "Cancelled"),
        ],
        default="draft", tracking=True, index=True,
    )

    # Three-level signing (Legea 10/1995) --------------------------------
    constructor_user_id = fields.Many2one(
        "res.users", string="Contractor", readonly=True, copy=False
    )
    constructor_date = fields.Date(string="Contractor Date", readonly=True, copy=False)
    diriginte_id = fields.Many2one(
        "res.partner", string="Site Supervisor",
        help="Authorized site supervisor who verifies the statement.",
    )
    diriginte_date = fields.Date(string="Supervisor Date", readonly=True, copy=False)
    beneficiary_date = fields.Date(string="Beneficiary Date", readonly=True, copy=False)

    line_ids = fields.One2many(
        "construction.work.statement.line", "statement_id", string="Lines",
        copy=True,
    )
    amount_manopera_period = fields.Monetary(
        string="Labor (Period)", compute="_compute_amounts", store=True,
        currency_field="currency_id",
    )
    amount_manopera_cumulated = fields.Monetary(
        string="Labor (Cumulated)", compute="_compute_amounts", store=True,
        currency_field="currency_id",
    )
    amount_period = fields.Monetary(
        string="Period Total", compute="_compute_amounts", store=True,
        currency_field="currency_id",
        help="Amount executed in the period = material + normed labor.",
    )
    amount_cumulated = fields.Monetary(
        string="Cumulated Total", compute="_compute_amounts", store=True,
        currency_field="currency_id",
    )
    amount_deviz = fields.Monetary(
        related="deviz_id.amount_total", string="Estimate Total", readonly=True
    )

    # Link to the decont(s) / invoicing document(s) generated from this
    # statement (project.site.invoice is the construction_site "decont").
    invoice_ids = fields.One2many(
        "project.site.invoice", "statement_id", string="Settlements"
    )
    invoice_count = fields.Integer(compute="_compute_invoice_amounts")
    amount_invoiced = fields.Monetary(
        compute="_compute_invoice_amounts", store=False,
        currency_field="currency_id",
        help="Amount invoiced through the settlements linked to this statement.",
    )
    amount_reconcile_diff = fields.Monetary(
        string="Statement vs Invoiced Difference",
        compute="_compute_invoice_amounts", store=False,
        currency_field="currency_id",
        help="Difference between the statement amount (period) and the "
             "amount invoiced through the settlement. Should be 0 when the "
             "settlement reflects the statement.",
    )

    @api.depends(
        "line_ids.amount_period", "line_ids.amount_cumulated",
        "line_ids.manopera_amount_period", "line_ids.manopera_amount_cumulated",
    )
    def _compute_amounts(self):
        for stmt in self:
            material_period = sum(stmt.line_ids.mapped("amount_period"))
            material_cumulated = sum(stmt.line_ids.mapped("amount_cumulated"))
            stmt.amount_manopera_period = sum(
                stmt.line_ids.mapped("manopera_amount_period")
            )
            stmt.amount_manopera_cumulated = sum(
                stmt.line_ids.mapped("manopera_amount_cumulated")
            )
            # The statement value that feeds the decont is the full executed
            # work: material + coupled normed manoperă.
            stmt.amount_period = material_period + stmt.amount_manopera_period
            stmt.amount_cumulated = (
                material_cumulated + stmt.amount_manopera_cumulated
            )

    @api.depends(
        "invoice_ids", "invoice_ids.state", "invoice_ids.invoice_id.amount_untaxed",
        "amount_period",
    )
    def _compute_invoice_amounts(self):
        for stmt in self:
            active = stmt.invoice_ids.filtered(lambda d: d.state != "cancel")
            stmt.invoice_count = len(active)
            stmt.amount_invoiced = sum(
                active.mapped("invoice_id.amount_untaxed")
            )
            stmt.amount_reconcile_diff = stmt.amount_period - stmt.amount_invoiced

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") in ("/", False):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "construction.work.statement"
                ) or "/"
        return super().create(vals_list)

    def copy(self, default=None):
        default = dict(default or {})
        default.setdefault("name", "/")
        default.setdefault("state", "draft")
        return super().copy(default)

    # ------------------------------------------------------------------
    # Line generation (used by the wizard)
    # ------------------------------------------------------------------
    def _prior_statements(self):
        """Confirmed/verified/approved statements of the same deviz that come
        before this one (used to compute the cumulative quantities)."""
        self.ensure_one()
        domain = [
            ("deviz_id", "=", self.deviz_id.id),
            ("state", "!=", "cancel"),
            ("id", "!=", self.id),
        ]
        return self.search(domain)

    def _generate_lines(self):
        """Build the statement lines from the deviz reference and the executed
        quantities of the underlying resource lines."""
        self.ensure_one()
        extractor = self.env["construction.resource.extractor"]
        deviz = self.deviz_id
        tasks = deviz._get_source_tasks()
        rows = extractor._extract_budget_rows(tasks)

        # Contracted quantity + price per budget line, taken from the deviz.
        deviz_by_budget = {
            l.budget_line_id.id: l for l in deviz.line_ids if l.budget_line_id
        }
        # Previously executed (cumulated) quantity per budget line.
        prior_lines = self.env["construction.work.statement.line"].search([
            ("statement_id.deviz_id", "=", deviz.id),
            ("statement_id.state", "!=", "cancel"),
            ("statement_id", "!=", self.id),
        ])
        prev_qty = {}
        for pl in prior_lines:
            prev_qty[pl.budget_line_id.id] = (
                prev_qty.get(pl.budget_line_id.id, 0.0) + pl.qty_period
            )

        self.line_ids.unlink()
        Task = self.env["project.task"]
        rate_by_task = {}
        vals = []
        index = 0
        for row in rows:
            # Labor is coupled to the material article via the installation
            # norm (below); the standalone 'labor' rows are not listed on the
            # statement document, exactly as on the deviz.
            if row["category"] == "labor":
                continue
            index += 1
            bl_id = row["budget_line_id"]
            deviz_line = deviz_by_budget.get(bl_id)
            qty_contract = deviz_line.qty if deviz_line else row["qty_planned"]
            price_unit = deviz_line.price_unit if deviz_line else row["price_unit"]
            qty_prev = prev_qty.get(bl_id, 0.0)
            # Executed quantities are cumulative totals on the source line, so
            # the increment for this period is what has not been billed in a
            # previous statement yet.
            qty_period = max(0.0, row["qty_executed"] - qty_prev)
            # Norm + rate: reuse the deviz line's coupled values when present
            # (statement stays consistent with the contracted deviz), else
            # resolve from the row + the task's labor rate.
            if deviz_line:
                norm_time_unit = deviz_line.norm_time_unit
                manopera_rate = deviz_line.manopera_rate
            else:
                norm_time_unit = row.get("norm_time_unit", 0.0) or 0.0
                manopera_rate = 0.0
                if norm_time_unit and row["task_id"]:
                    tid = row["task_id"]
                    if tid not in rate_by_task:
                        rate_by_task[tid] = Task.browse(tid)._deviz_labor_rate()
                    manopera_rate = rate_by_task[tid]
            vals.append((0, 0, {
                "sequence": index * 10,
                "category": row["category"],
                "task_id": row["task_id"],
                "budget_line_id": bl_id,
                "source_model": row["source_model"],
                "source_res_id": row["source_res_id"],
                "deviz_line_id": deviz_line.id if deviz_line else False,
                "name": row["name"],
                "product_id": row["product_id"],
                "uom_name": row["uom_name"],
                "qty_contract": qty_contract,
                "qty_prev": qty_prev,
                "qty_period": qty_period,
                "price_unit": price_unit,
                "norm_time_unit": norm_time_unit,
                "manopera_rate": manopera_rate,
            }))
        self.line_ids = vals
        return True

    # ------------------------------------------------------------------
    # Three-level workflow
    # ------------------------------------------------------------------
    def action_confirm_constructor(self):
        for stmt in self:
            if not stmt.line_ids:
                raise UserError(_("A statement without lines cannot be confirmed."))
            stmt.write({
                "state": "constructor",
                "constructor_user_id": self.env.user.id,
                "constructor_date": fields.Date.context_today(stmt),
            })

    def action_verify_diriginte(self):
        for stmt in self:
            if not stmt.diriginte_id:
                raise UserError(_(
                    "Select the site supervisor before verification."
                ))
            stmt.write({
                "state": "diriginte",
                "diriginte_date": fields.Date.context_today(stmt),
            })

    def action_approve_beneficiary(self):
        for stmt in self:
            stmt.write({
                "state": "approved",
                "beneficiary_date": fields.Date.context_today(stmt),
            })

    def action_cancel(self):
        self.write({"state": "cancel"})

    def action_draft(self):
        self.write({
            "state": "draft",
            "constructor_user_id": False,
            "constructor_date": False,
            "diriginte_date": False,
            "beneficiary_date": False,
        })

    # ------------------------------------------------------------------
    # Decont / invoicing (feeds the construction_site "decont",
    # project.site.invoice, which then generates the customer invoice)
    # ------------------------------------------------------------------
    def action_create_decont(self):
        """Create a client decont (project.site.invoice) fed from this
        statement: one line per task, valued at the amount executed in the
        period. The base flows FROM the statement INTO the decont."""
        self.ensure_one()
        if self.state not in ("diriginte", "approved"):
            raise UserError(_(
                "The settlement is generated from a verified/approved statement."
            ))
        tasks = self.line_ids.mapped("task_id")
        decont = self.env["project.site.invoice"].create({
            "project_id": self.project_id.id,
            "task_ids": [(6, 0, tasks.ids)],
            "settlement_type": "client",
            "invoicing_type": "statement",
            "statement_id": self.id,
        })
        decont._populate_decont_lines_from_statement()
        return {
            "type": "ir.actions.act_window",
            "name": _("Settlement"),
            "res_model": "project.site.invoice",
            "res_id": decont.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_view_decont(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Settlements"),
            "res_model": "project.site.invoice",
            "view_mode": "list,form",
            "domain": [("statement_id", "=", self.id)],
            "context": {"default_statement_id": self.id},
        }

    # ------------------------------------------------------------------
    # Reporting helpers
    # ------------------------------------------------------------------
    def _category_labels(self):
        """Category labels translated in the language of the environment."""
        return dict(
            self.line_ids._fields["category"]._description_selection(self.env)
        )

    def lines_by_category(self):
        self.ensure_one()
        groups = []
        labels = self._category_labels()
        for category in CATEGORY_ORDER:
            lines = self.line_ids.filtered(lambda l, c=category: l.category == c)
            if lines:
                groups.append((
                    labels[category],
                    lines,
                    sum(lines.mapped("amount_period")),
                    sum(lines.mapped("amount_cumulated")),
                ))
        return groups

    # -- Per-article (normed) presentation -----------------------------------
    def material_lines(self):
        """Material articles carrying their coupled (normed) manoperă."""
        self.ensure_one()
        return self.line_ids.filtered(lambda l: l.category == "material")

    def other_category_groups(self):
        """Non-material, non-labor categories (plain value presentation)."""
        self.ensure_one()
        groups = []
        labels = self._category_labels()
        for category in CATEGORY_ORDER:
            if category in ("material", "labor"):
                continue
            lines = self.line_ids.filtered(lambda l, c=category: l.category == c)
            if lines:
                groups.append((
                    labels[category],
                    lines,
                    sum(lines.mapped("amount_period")),
                    sum(lines.mapped("amount_cumulated")),
                ))
        return groups

    def lines_without_norm(self):
        """Material articles executed in the period but lacking an
        installation norm (hence no coupled manoperă) — flagged on the PDF."""
        self.ensure_one()
        return self.material_lines().filtered(
            lambda l: l.qty_period and not l.norm_time_unit
        )


class ConstructionWorkStatementLine(models.Model):
    _name = "construction.work.statement.line"
    _description = "Work Statement Line"
    _order = "sequence, id"

    statement_id = fields.Many2one(
        "construction.work.statement", string="Statement", required=True,
        ondelete="cascade", index=True,
    )
    sequence = fields.Integer(default=10)
    category = fields.Selection(CATEGORY_SELECTION, string="Category", required=True)
    task_id = fields.Many2one("project.task", string="Task", ondelete="set null")
    budget_line_id = fields.Many2one(
        "project.cashflow.budget.line", string="Budget Line", ondelete="set null"
    )
    source_model = fields.Char(string="Source Model")
    source_res_id = fields.Integer(string="Source ID")
    deviz_line_id = fields.Many2one(
        "construction.deviz.line", string="Estimate Line", ondelete="set null"
    )
    name = fields.Text(string="Description", required=True)
    product_id = fields.Many2one("product.product", string="Product")
    uom_name = fields.Char(string="UoM")

    qty_contract = fields.Float(string="Contracted Qty", default=0.0)
    qty_prev = fields.Float(string="Executed Before", default=0.0)
    qty_period = fields.Float(string="Executed This Period", default=0.0)
    qty_cumulated = fields.Float(
        string="Cumulated Qty", compute="_compute_quantities", store=True
    )
    qty_remaining = fields.Float(
        string="Remaining Qty", compute="_compute_quantities", store=True
    )

    price_unit = fields.Monetary(string="Unit Price", currency_field="currency_id")
    amount_period = fields.Monetary(
        string="Period Amount", compute="_compute_amounts", store=True,
        currency_field="currency_id",
    )
    amount_cumulated = fields.Monetary(
        string="Cumulated Amount", compute="_compute_amounts", store=True,
        currency_field="currency_id",
    )
    # -- Coupled (normed) labor, executed per period / cumulated -------------
    norm_time_unit = fields.Float(
        string="Norm (min/unit)",
        help="Normed labor time per material unit (minutes).",
    )
    manopera_rate = fields.Monetary(
        string="Labor Rate", currency_field="currency_id",
    )
    manopera_hours_period = fields.Float(
        string="Labor Hours (Period)", compute="_compute_manopera",
        store=True, help="Normed hours executed in the period = "
                         "period quantity × norm / 60.",
    )
    manopera_hours_cumulated = fields.Float(
        string="Labor Hours (Cumulated)", compute="_compute_manopera", store=True,
    )
    manopera_amount_period = fields.Monetary(
        string="Labor Amount (Period)", compute="_compute_manopera",
        store=True, currency_field="currency_id",
    )
    manopera_amount_cumulated = fields.Monetary(
        string="Labor Amount (Cumulated)", compute="_compute_manopera",
        store=True, currency_field="currency_id",
    )
    article_amount_period = fields.Monetary(
        string="Article Total (Period)", compute="_compute_manopera",
        store=True, currency_field="currency_id",
        help="Material + normed labor, for the period.",
    )
    article_amount_cumulated = fields.Monetary(
        string="Article Total (Cumulated)", compute="_compute_manopera",
        store=True, currency_field="currency_id",
    )
    currency_id = fields.Many2one(
        "res.currency", related="statement_id.currency_id", readonly=True
    )

    @api.depends("qty_prev", "qty_period", "qty_contract")
    def _compute_quantities(self):
        for line in self:
            line.qty_cumulated = line.qty_prev + line.qty_period
            line.qty_remaining = line.qty_contract - line.qty_cumulated

    @api.depends("qty_period", "qty_cumulated", "price_unit")
    def _compute_amounts(self):
        for line in self:
            line.amount_period = line.qty_period * line.price_unit
            line.amount_cumulated = line.qty_cumulated * line.price_unit

    @api.depends(
        "qty_period", "qty_cumulated", "norm_time_unit", "manopera_rate",
        "amount_period", "amount_cumulated",
    )
    def _compute_manopera(self):
        for line in self:
            line.manopera_hours_period = (
                line.qty_period * line.norm_time_unit / 60.0
            )
            line.manopera_hours_cumulated = (
                line.qty_cumulated * line.norm_time_unit / 60.0
            )
            line.manopera_amount_period = (
                line.manopera_hours_period * line.manopera_rate
            )
            line.manopera_amount_cumulated = (
                line.manopera_hours_cumulated * line.manopera_rate
            )
            line.article_amount_period = (
                line.amount_period + line.manopera_amount_period
            )
            line.article_amount_cumulated = (
                line.amount_cumulated + line.manopera_amount_cumulated
            )
