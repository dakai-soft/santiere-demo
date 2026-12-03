# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from .resource_extractor import CATEGORY_SELECTION, CATEGORY_ORDER


class ConstructionDeviz(models.Model):
    _name = "construction.deviz"
    _description = "Work Estimate"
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
        help="Tasks covered by the estimate. Leave empty for the whole project.",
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
    amount_material = fields.Monetary(
        string="Total Materials/Resources", compute="_compute_amount_total",
        store=True, currency_field="currency_id",
        help="Value of the resources (material/equipment/transport/"
             "subcontracting), without labor.",
    )
    amount_manopera = fields.Monetary(
        string="Total Labor", compute="_compute_amount_total", store=True,
        currency_field="currency_id",
        help="Value of the normed labor coupled to the materials (normed "
             "hours × hourly rate).",
    )
    amount_total = fields.Monetary(
        compute="_compute_amount_total", store=True, currency_field="currency_id"
    )
    line_count = fields.Integer(compute="_compute_line_count")
    statement_ids = fields.One2many(
        "construction.work.statement", "deviz_id", string="Work Statements"
    )
    statement_count = fields.Integer(compute="_compute_statement_count")

    @api.depends("line_ids.amount", "line_ids.manopera_amount")
    def _compute_amount_total(self):
        for deviz in self:
            deviz.amount_material = sum(deviz.line_ids.mapped("amount"))
            deviz.amount_manopera = sum(
                deviz.line_ids.mapped("manopera_amount")
            )
            deviz.amount_total = deviz.amount_material + deviz.amount_manopera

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
                    "Lines can only be regenerated while the estimate is in "
                    "Draft state."
                ))
            deviz.line_ids.unlink()
            rows = extractor._extract_budget_rows(deviz._get_source_tasks())
            Task = self.env["project.task"]
            rate_by_task = {}
            vals = []
            index = 0
            for row in rows:
                # Labor is not listed on its own: it is coupled to the material
                # article through the installation norm (see below), so the
                # separate 'labor' rows are dropped from the deviz document.
                if row["category"] == "labor":
                    continue
                index += 1
                norm_time_unit = row.get("norm_time_unit", 0.0) or 0.0
                manopera_rate = 0.0
                if norm_time_unit and row["task_id"]:
                    task_id = row["task_id"]
                    if task_id not in rate_by_task:
                        rate_by_task[task_id] = Task.browse(
                            task_id
                        )._deviz_labor_rate()
                    manopera_rate = rate_by_task[task_id]
                vals.append((0, 0, {
                    "sequence": index * 10,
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
                    "norm_time_unit": norm_time_unit,
                    "manopera_rate": manopera_rate,
                }))
            deviz.line_ids = vals
        return True

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_confirm(self):
        for deviz in self:
            if not deviz.line_ids:
                raise UserError(_("An estimate without lines cannot be confirmed."))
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
                "Work statements can only be generated from a confirmed estimate."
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
    def _category_labels(self):
        """Category labels translated in the language of the environment."""
        return dict(
            self.line_ids._fields["category"]._description_selection(self.env)
        )

    def lines_by_category(self):
        """Return an ordered list of ``(label, lines, subtotal)`` tuples for
        the PDF, one entry per non-empty resource category."""
        self.ensure_one()
        groups = []
        labels = self._category_labels()
        for category in CATEGORY_ORDER:
            lines = self.line_ids.filtered(lambda l, c=category: l.category == c)
            if lines:
                groups.append((
                    labels[category],
                    lines,
                    sum(lines.mapped("amount")),
                ))
        return groups

    # -- Per-article (normed) presentation -----------------------------------
    def material_lines(self):
        """Material articles, each carrying its coupled (normed) manoperă —
        the classic per-article deviz line (material + manoperă)."""
        self.ensure_one()
        return self.line_ids.filtered(lambda l: l.category == "material")

    def other_category_groups(self):
        """Ordered ``(label, lines, subtotal)`` for the non-material, non-labor
        categories (utilaj / transport / subcontractare / altele), which are
        not norm-coupled and keep a plain value presentation."""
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
                    sum(lines.mapped("amount")),
                ))
        return groups

    def lines_without_norm(self):
        """Material articles that carry a quantity but no installation norm,
        hence no coupled manoperă — surfaced as a warning on the document so
        the missing norms can be completed."""
        self.ensure_one()
        return self.material_lines().filtered(
            lambda l: l.qty and not l.norm_time_unit
        )


class ConstructionDevizLine(models.Model):
    _name = "construction.deviz.line"
    _description = "Work Estimate Line"
    _order = "sequence, id"

    deviz_id = fields.Many2one(
        "construction.deviz", string="Estimate", required=True, ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    category = fields.Selection(CATEGORY_SELECTION, string="Category", required=True)
    task_id = fields.Many2one("project.task", string="Task", ondelete="set null")
    budget_line_id = fields.Many2one(
        "project.cashflow.budget.line", string="Budget Line", ondelete="set null",
        help="Budget line (project_cash_flow) the article comes from.",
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
    # -- Coupled (normed) labor on the same article line ---------------------
    norm_time_unit = fields.Float(
        string="Norm (min/unit)",
        help="Normed labor time per material unit (minutes), from the norm "
             "catalog. 0 = no norm → no coupled labor.",
    )
    manopera_hours = fields.Float(
        string="Labor (hours)", compute="_compute_manopera", store=True,
        help="Normed labor hours = quantity × norm / 60.",
    )
    manopera_rate = fields.Monetary(
        string="Labor Rate", currency_field="currency_id",
        help="Hourly rate (employee → department → task) applied to the normed "
             "labor.",
    )
    manopera_amount = fields.Monetary(
        string="Labor Amount", compute="_compute_manopera", store=True,
        currency_field="currency_id",
    )
    article_amount = fields.Monetary(
        string="Article Total", compute="_compute_manopera", store=True,
        currency_field="currency_id",
        help="Material amount + normed labor amount.",
    )
    currency_id = fields.Many2one(
        "res.currency", related="deviz_id.currency_id", readonly=True
    )

    @api.depends("qty", "price_unit")
    def _compute_amount(self):
        for line in self:
            line.amount = line.qty * line.price_unit

    @api.depends("qty", "norm_time_unit", "manopera_rate", "amount")
    def _compute_manopera(self):
        for line in self:
            line.manopera_hours = line.qty * line.norm_time_unit / 60.0
            line.manopera_amount = line.manopera_hours * line.manopera_rate
            line.article_amount = line.amount + line.manopera_amount
