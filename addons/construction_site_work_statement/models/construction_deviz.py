# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from .resource_extractor import CATEGORY_SELECTION, CATEGORY_LABELS, CATEGORY_ORDER


class ConstructionDeviz(models.Model):
    _name = "construction.deviz"
    _description = "Deviz de Lucrări"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    name = fields.Char(
        string="Number", default="/", copy=False, readonly=True, index=True
    )
    project_id = fields.Many2one(
        "project.project", string="Project", required=True, ondelete="cascade",
        tracking=True,
    )
    task_ids = fields.Many2many(
        "project.task", string="Tasks",
        domain="[('project_id', '=', project_id)]",
        help="Task-urile acoperite de deviz. Lăsat gol = întreg proiectul.",
    )
    date = fields.Date(
        string="Date", default=fields.Date.context_today, tracking=True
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
            ("confirmed", "Confirmed"),
            ("cancel", "Cancelled"),
        ],
        default="draft", tracking=True, index=True,
    )
    line_ids = fields.One2many(
        "construction.deviz.line", "deviz_id", string="Lines", copy=True
    )
    amount_total = fields.Monetary(
        compute="_compute_amount_total", store=True, currency_field="currency_id"
    )
    line_count = fields.Integer(compute="_compute_line_count")
    statement_ids = fields.One2many(
        "construction.work.statement", "deviz_id", string="Work Statements"
    )
    statement_count = fields.Integer(compute="_compute_statement_count")

    @api.depends("line_ids.amount")
    def _compute_amount_total(self):
        for deviz in self:
            deviz.amount_total = sum(deviz.line_ids.mapped("amount"))

    @api.depends("line_ids")
    def _compute_line_count(self):
        for deviz in self:
            deviz.line_count = len(deviz.line_ids)

    @api.depends("statement_ids")
    def _compute_statement_count(self):
        for deviz in self:
            deviz.statement_count = len(deviz.statement_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") in ("/", False):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "construction.deviz"
                ) or "/"
        return super().create(vals_list)

    def copy(self, default=None):
        default = dict(default or {})
        default.setdefault("name", "/")
        default.setdefault("state", "draft")
        return super().copy(default)

    # ------------------------------------------------------------------
    # Line generation
    # ------------------------------------------------------------------
    def _get_source_tasks(self):
        self.ensure_one()
        return self.task_ids or self.project_id.task_ids

    def action_generate_lines(self):
        """(Re)build the deviz lines from the planned budget lines of the
        tasks (project_cash_flow), enriched with quantities from the linked
        resource lines."""
        extractor = self.env["construction.resource.extractor"]
        for deviz in self:
            if deviz.state != "draft":
                raise UserError(_(
                    "Liniile pot fi regenerate doar cât timp devizul este în "
                    "starea Draft."
                ))
            deviz.line_ids.unlink()
            rows = extractor._extract_budget_rows(deviz._get_source_tasks())
            vals = []
            for index, row in enumerate(rows):
                vals.append((0, 0, {
                    "sequence": (index + 1) * 10,
                    "category": row["category"],
                    "task_id": row["task_id"],
                    "budget_line_id": row["budget_line_id"],
                    "source_model": row["source_model"],
                    "source_res_id": row["source_res_id"],
                    "name": row["name"],
                    "product_id": row["product_id"],
                    "uom_name": row["uom_name"],
                    "qty": row["qty_planned"],
                    "price_unit": row["price_unit"],
                }))
            deviz.line_ids = vals
        return True

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_confirm(self):
        for deviz in self:
            if not deviz.line_ids:
                raise UserError(_(
                    "Nu se poate confirma un deviz fără linii."
                ))
            deviz.state = "confirmed"

    def action_cancel(self):
        self.write({"state": "cancel"})

    def action_draft(self):
        self.write({"state": "draft"})

    def action_view_statements(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Work Statements"),
            "res_model": "construction.work.statement",
            "view_mode": "list,form",
            "domain": [("deviz_id", "=", self.id)],
            "context": {
                "default_deviz_id": self.id,
                "default_project_id": self.project_id.id,
            },
        }

    def action_new_statement(self):
        """Open the work statement generation wizard prefilled with this deviz."""
        self.ensure_one()
        if self.state != "confirmed":
            raise UserError(_(
                "Situațiile de lucrări se pot genera doar dintr-un deviz confirmat."
            ))
        return {
            "type": "ir.actions.act_window",
            "name": _("Generate Work Statement"),
            "res_model": "construction.work.statement.generate.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_deviz_id": self.id,
                "default_project_id": self.project_id.id,
            },
        }

    # ------------------------------------------------------------------
    # Reporting helpers
    # ------------------------------------------------------------------
    def lines_by_category(self):
        """Return an ordered list of ``(label, lines, subtotal)`` tuples for
        the PDF, one entry per non-empty resource category."""
        self.ensure_one()
        groups = []
        for category in CATEGORY_ORDER:
            lines = self.line_ids.filtered(lambda l, c=category: l.category == c)
            if lines:
                groups.append((
                    CATEGORY_LABELS[category],
                    lines,
                    sum(lines.mapped("amount")),
                ))
        return groups


class ConstructionDevizLine(models.Model):
    _name = "construction.deviz.line"
    _description = "Linie Deviz de Lucrări"
    _order = "sequence, id"

    deviz_id = fields.Many2one(
        "construction.deviz", string="Deviz", required=True, ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    category = fields.Selection(CATEGORY_SELECTION, string="Category", required=True)
    task_id = fields.Many2one("project.task", string="Task", ondelete="set null")
    budget_line_id = fields.Many2one(
        "project.cashflow.budget.line", string="Budget Line", ondelete="set null",
        help="Linia de buget (project_cash_flow) din care provine articolul.",
    )
    source_model = fields.Char(string="Source Model")
    source_res_id = fields.Integer(string="Source ID")
    name = fields.Text(string="Description", required=True)
    product_id = fields.Many2one("product.product", string="Product")
    uom_name = fields.Char(string="UoM")
    qty = fields.Float(string="Quantity", default=0.0)
    price_unit = fields.Monetary(string="Unit Price", currency_field="currency_id")
    amount = fields.Monetary(
        string="Amount", compute="_compute_amount", store=True,
        currency_field="currency_id",
    )
    currency_id = fields.Many2one(
        "res.currency", related="deviz_id.currency_id", readonly=True
    )

    @api.depends("qty", "price_unit")
    def _compute_amount(self):
        for line in self:
            line.amount = line.qty * line.price_unit
