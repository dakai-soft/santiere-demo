# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

RISK_SELECTION = [
    ("0_ok", "On Track"),
    ("1_warning", "Warning"),
    ("2_risk", "Risk"),
]


class ConstructionSitePortfolioReport(models.Model):
    """Construction site portfolio: one row per project, in company currency.

    Computation rules (avoid counting amounts twice):

    * planned/actual revenue and cost come only from the main tasks
      (`parent_id IS NULL`), because they already include their sub-tasks;
    * the costs per category come from all tasks, each one having only
      its own lines;
    * invoiced and collected come from the posted customer invoices linked to
      the project tasks; collected is the paid part of each invoice;
    * all costs are positive (they are negative in the base model).

    Earned value indicators, so that a problem shows early, not only once the
    whole budget is spent:

    * contract value = contracted (estimates) or, without estimates, planned revenue;
    * progress = executed / contracted or, without estimates, invoiced / planned revenue;
    * budget at progress = planned cost × progress;
    * cost overrun = actual cost − budget at progress (when positive);
    * estimated cost at completion = actual cost / progress;
    * forecast margin = contract value − estimated cost at completion.

    Contracted and executed (estimates, work statements) are 0 here and are
    filled in by `construction_site_dashboard_work_statement` through
    `_progress_join()`.
    """

    _name = "construction.site.portfolio.report"
    _inherit = "construction.site.state.mixin"
    _description = "Construction Site Portfolio"
    _auto = False
    _rec_name = "project_id"
    _order = "risk_level desc nulls last, cost_overrun desc, project_id"
    _depends = {
        "project.project": [
            "partner_id", "user_id", "company_id", "stage_id", "category_id",
            "date_start", "date", "is_construction_site", "active", "account_id",
        ],
        "account.analytic.line": ["account_id", "amount", "date"],
        "project.task": [
            "project_id", "parent_id", "company_id", "company_currency_id", "is_construction_site",
            "planned_revenue_company", "planned_cost_company", "cost_company",
        ],
        "account.move": ["state", "move_type", "amount_total_signed", "amount_residual_signed"],
        "account.move.line": ["balance", "task_id", "account_id", "move_id"],
        "account.account": ["account_type"],
    }

    # Risk level thresholds, as fractions.
    _risk_cost_ratio = 1.10      # cost > 110% of the budget at progress
    _warning_margin_gap = 0.05   # forecast margin 5 pp below the planned one
    _warning_wip_ratio = 0.10    # executed not invoiced > 10% of the contract
    _warning_unpaid_ratio = 0.30  # not collected > 30% of invoiced

    project_id = fields.Many2one("project.project", string="Construction Site", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    user_id = fields.Many2one("res.users", string="Project Manager", readonly=True)
    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    stage_id = fields.Many2one("project.project.stage", string="Stage", readonly=True)
    category_id = fields.Many2one("project.category", string="Project Category", readonly=True)
    date_start = fields.Date(string="Start Date", readonly=True)
    date_end = fields.Date(string="End Date", readonly=True)

    contracted = fields.Monetary(string="Contracted (Estimate)", readonly=True)
    executed = fields.Monetary(string="Executed", readonly=True)
    planned_revenue = fields.Monetary(string="Planned Revenue", readonly=True)
    invoiced = fields.Monetary(string="Invoiced", readonly=True)
    paid = fields.Monetary(string="Collected", readonly=True)
    unpaid = fields.Monetary(string="Invoiced Not Collected", readonly=True)
    executed_not_invoiced = fields.Monetary(string="Executed Not Invoiced", readonly=True)

    contract_value = fields.Monetary(string="Contract Value", readonly=True)
    progress = fields.Float(string="Progress", readonly=True, aggregator=None)
    earned_value = fields.Monetary(string="Earned Value", readonly=True)

    planned_cost = fields.Monetary(string="Planned Cost", readonly=True)
    budget_at_progress = fields.Monetary(string="Budget at Progress", readonly=True)
    cost = fields.Monetary(string="Actual Cost", readonly=True)
    cost_overrun = fields.Monetary(string="Cost Overrun", readonly=True)
    remaining_budget = fields.Monetary(string="Remaining Budget", readonly=True)
    estimated_cost = fields.Monetary(string="Estimated Cost at Completion", readonly=True)
    planned_margin = fields.Monetary(string="Planned Margin", readonly=True)
    margin = fields.Monetary(string="Actual Margin", readonly=True)
    forecast_margin = fields.Monetary(string="Forecast Margin at Completion", readonly=True)

    employee_cost = fields.Monetary(string="Labour Cost", readonly=True)
    equipment_cost = fields.Monetary(string="Equipment Cost", readonly=True)
    transport_cost = fields.Monetary(string="Transport Cost", readonly=True)
    subcontracting_cost = fields.Monetary(string="Subcontracting Cost", readonly=True)
    material_cost = fields.Monetary(string="Material Cost", readonly=True)
    employee_planned_cost = fields.Monetary(string="Planned Labour Cost", readonly=True)
    equipment_planned_cost = fields.Monetary(string="Planned Equipment Cost", readonly=True)
    transport_planned_cost = fields.Monetary(string="Planned Transport Cost", readonly=True)
    subcontracting_planned_cost = fields.Monetary(
        string="Planned Subcontracting Cost", readonly=True)
    material_planned_cost = fields.Monetary(string="Planned Material Cost", readonly=True)

    risk_level = fields.Selection(RISK_SELECTION, string="Risk Level", readonly=True,
                                  help="Only for construction sites in execution.")
    risk_reason = fields.Char(string="Risk Reason", readonly=True)

    closing_date = fields.Date(string="Acceptance Date", readonly=True)
    warranty_end_date = fields.Date(string="Warranty End", readonly=True)
    warranty_cost = fields.Monetary(string="Cost after Acceptance", readonly=True,
                                    help="Costs recorded on the project after the acceptance date.")
    warranty_days_left = fields.Integer(string="Warranty Days Left", readonly=True, aggregator=None)
    warranty_expiring = fields.Boolean(string="Warranty Expiring within 90 Days", readonly=True)
    guarantee_balance = fields.Monetary(
        string="Retentions to Recover", readonly=True,
        help="Balance of the active performance guarantees on the analytic account of the construction site.")
    guarantee_expiration = fields.Date(string="Retention Expiry", readonly=True)

    # ------------------------------------------------------------------
    # Costs per category: the columns are missing when the module is not installed.
    _cost_categories = ("employee", "equipment", "transport", "subcontracting", "material")

    def _category_columns(self):
        task_fields = self.env["project.task"]._fields
        columns = []
        for category in self._cost_categories:
            for kind, column in (("cost", f"{category}_cost_company"),
                                 ("planned_cost", f"{category}_planned_cost_company")):
                expr = f"-SUM(t.{column})" if column in task_fields else "0.0"
                columns.append(f"{expr} AS {category}_{kind}")
        return ",\n                ".join(columns)

    def _progress_join(self):
        """Contracted and executed per project; overridden by the estimates module."""
        return """
            LEFT JOIN (
                SELECT NULL::integer AS project_id,
                       0.0::numeric AS contracted,
                       0.0::numeric AS executed
                WHERE FALSE
            ) progress ON progress.project_id = p.id
        """

    def _guarantee_join(self):
        """Retention guarantees per project; overridden by the guarantees module."""
        return """
            LEFT JOIN (
                SELECT NULL::integer AS project_id,
                       0.0::numeric AS balance,
                       NULL::date AS expiration
                WHERE FALSE
            ) guarantee ON guarantee.project_id = p.id
        """

    def _base_query(self):
        return f"""
            SELECT
                p.id AS id,
                p.id AS project_id,
                p.partner_id,
                p.user_id,
                COALESCE(p.company_id, main.company_id) AS company_id,
                main.currency_id,
                p.stage_id,
                p.category_id,
                p.date_start,
                p.date AS date_end,
                {self._site_state_sql()} AS site_state,
                closing.closed_date AS closing_date,
                closing.warranty_end_date,
                COALESCE(after_reception.amount, 0.0) AS warranty_cost,
                COALESCE(guarantee.balance, 0.0) AS guarantee_balance,
                guarantee.expiration AS guarantee_expiration,
                COALESCE(progress.contracted, 0.0) AS contracted,
                COALESCE(progress.executed, 0.0) AS executed,
                COALESCE(main.planned_revenue, 0.0) AS planned_revenue,
                COALESCE(inv.invoiced, 0.0) AS invoiced,
                COALESCE(inv.paid, 0.0) AS paid,
                COALESCE(main.planned_cost, 0.0) AS planned_cost,
                COALESCE(main.cost, 0.0) AS cost,
                {', '.join(f'COALESCE(cat.{c}_{k}, 0.0) AS {c}_{k}'
                           for c in self._cost_categories
                           for k in ('cost', 'planned_cost'))}
            FROM project_project p
            LEFT JOIN (
                SELECT t.project_id,
                       MIN(t.company_id) AS company_id,
                       MIN(t.company_currency_id) AS currency_id,
                       SUM(t.planned_revenue_company) AS planned_revenue,
                       -SUM(t.planned_cost_company) AS planned_cost,
                       -SUM(t.cost_company) AS cost
                FROM project_task t
                WHERE t.parent_id IS NULL AND t.is_construction_site
                GROUP BY t.project_id
            ) main ON main.project_id = p.id
            LEFT JOIN (
                SELECT t.project_id,
                {self._category_columns()}
                FROM project_task t
                WHERE t.is_construction_site
                GROUP BY t.project_id
            ) cat ON cat.project_id = p.id
            LEFT JOIN (
                SELECT t.project_id,
                       SUM(-aml.balance) AS invoiced,
                       SUM(-aml.balance * CASE
                           WHEN am.amount_total_signed = 0 THEN 0
                           ELSE 1 - am.amount_residual_signed / am.amount_total_signed
                       END) AS paid
                FROM account_move_line aml
                JOIN account_move am ON am.id = aml.move_id
                JOIN account_account acc ON acc.id = aml.account_id
                JOIN project_task t ON t.id = aml.task_id
                WHERE am.state = 'posted'
                  AND am.move_type IN ('out_invoice', 'out_refund')
                  AND acc.account_type IN ('income', 'income_other')
                GROUP BY t.project_id
            ) inv ON inv.project_id = p.id
            {self._progress_join()}
            {self._site_closing_join()}
            LEFT JOIN LATERAL (
                SELECT SUM(-aal.amount) AS amount
                FROM account_analytic_line aal
                WHERE aal.account_id = p.account_id AND aal.amount < 0
                  AND aal.date > closing.closed_date
            ) after_reception ON TRUE
            {self._guarantee_join()}
            WHERE p.is_construction_site
        """

    def _progress_query(self):
        """Contract value and progress, on top of the base query."""
        return f"""
            SELECT b.*,
                   CASE WHEN b.contracted > 0 THEN b.contracted
                        ELSE b.planned_revenue END AS contract_value,
                   LEAST(CASE
                       WHEN b.contracted > 0 THEN b.executed / b.contracted
                       WHEN b.planned_revenue > 0 THEN b.invoiced / b.planned_revenue
                       ELSE 0.0
                   END, 1.0) AS progress,
                   CASE WHEN b.contracted > 0 THEN b.executed
                        ELSE b.invoiced END AS earned_value
            FROM ({self._base_query()}) b
        """

    @property
    def _table_query(self):
        return f"""
            SELECT m.*,
                   m.invoiced - m.paid AS unpaid,
                   GREATEST(m.executed - m.invoiced, 0.0) AS executed_not_invoiced,
                   m.planned_cost * m.progress AS budget_at_progress,
                   GREATEST(m.cost - m.planned_cost * m.progress, 0.0) AS cost_overrun,
                   m.planned_cost - m.cost AS remaining_budget,
                   {self._estimated_cost_sql()} AS estimated_cost,
                   m.contract_value - m.planned_cost AS planned_margin,
                   m.earned_value - m.cost AS margin,
                   m.contract_value - {self._estimated_cost_sql()} AS forecast_margin,
                   (m.warranty_end_date - CURRENT_DATE) AS warranty_days_left,
                   (m.site_state = 'warranty'
                    AND m.warranty_end_date - CURRENT_DATE <= 90) AS warranty_expiring,
                   CASE
                       WHEN m.site_state <> 'execution' THEN NULL
                       WHEN {" OR ".join(self._risk_conditions().values())} THEN '2_risk'
                       WHEN {" OR ".join(self._warning_conditions().values())} THEN '1_warning'
                       ELSE '0_ok'
                   END AS risk_level,
                   CASE WHEN m.site_state = 'execution'
                        THEN NULLIF(CONCAT_WS('; ', {self._reason_sql()}), '') END AS risk_reason
            FROM ({self._progress_query()}) m
        """

    def _estimated_cost_sql(self):
        return ("(CASE WHEN m.progress > 0 THEN GREATEST(m.cost / m.progress, m.cost)"
                " ELSE GREATEST(m.planned_cost, m.cost) END)")

    def _risk_conditions(self):
        """Reason (in the user's language) -> SQL condition for the "Risk" level."""
        over_budget = self.env._("cost over budget")
        estimated_loss = self.env._("estimated loss at completion")
        return {
            over_budget: (
                f"(m.planned_cost > 0 AND m.progress > 0"
                f" AND m.cost > m.planned_cost * m.progress * {self._risk_cost_ratio})"),
            estimated_loss: (
                f"(m.contract_value > 0 AND m.cost > 0"
                f" AND m.contract_value < {self._estimated_cost_sql()})"),
        }

    def _warning_conditions(self):
        """Reason (in the user's language) -> SQL condition for the "Warning" level."""
        above_pace = self.env._("cost above the planned pace")
        margin_below_plan = self.env._("forecast margin below plan")
        not_invoiced = self.env._("executed not invoiced")
        late_collections = self.env._("late collections")
        return {
            above_pace: (
                "(m.planned_cost > 0 AND m.progress > 0"
                " AND m.cost > m.planned_cost * m.progress"
                f" AND m.cost <= m.planned_cost * m.progress * {self._risk_cost_ratio})"),
            margin_below_plan: (
                f"(m.contract_value > 0 AND m.cost > 0"
                f" AND (m.contract_value - {self._estimated_cost_sql()}) / m.contract_value"
                f" < (m.contract_value - m.planned_cost) / m.contract_value"
                f" - {self._warning_margin_gap})"),
            not_invoiced: (
                f"(m.contracted > 0"
                f" AND m.executed - m.invoiced > m.contracted * {self._warning_wip_ratio})"),
            late_collections: (
                f"(m.invoiced > 0 AND m.invoiced - m.paid > m.invoiced * {self._warning_unpaid_ratio})"),
        }

    def _reason_sql(self):
        conditions = {**self._risk_conditions(), **self._warning_conditions()}
        return ", ".join(
            "CASE WHEN {} THEN '{}' END".format(condition, reason.replace("'", "''"))
            for reason, condition in conditions.items()
        )
