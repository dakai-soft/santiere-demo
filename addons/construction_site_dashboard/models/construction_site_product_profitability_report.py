# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ConstructionSiteProductProfitabilityReport(models.Model):
    """Profitability by parent product, in company currency.

    One row per main task of a construction site. The main task comes from the
    contract line (sale order), so the product of the line is the
    "parent product"; materials and resources are on the task and sub-tasks.

    * total revenue and cost come from the main task, which already includes
      its sub-tasks;
    * the costs per category are summed over the whole task sub-tree;
    * costs are positive;
    * actual margin = earned value − cost, where the earned value is the
      executed amount of the work statements (when there are estimates) or the invoiced one;
    * forecast margin at completion = contract value − cost / progress.

    Contracted and executed per task come from
    `construction_site_dashboard_work_statement` through `_progress_join()`.
    """

    _name = "construction.site.product.profitability.report"
    _inherit = "construction.site.state.mixin"
    _description = "Construction Site Profitability by Parent Product"
    _auto = False
    _rec_name = "task_id"
    _order = "project_id, task_id"
    _depends = {
        "project.project": ["partner_id", "user_id", "company_id", "stage_id", "date_start", "active"],
        "project.task": [
            "project_id", "parent_id", "company_id", "company_currency_id", "is_construction_site",
            "sale_line_id", "planned_revenue_company", "revenue_company",
            "planned_cost_company", "cost_company",
        ],
        "sale.order.line": ["product_id", "order_id"],
        "sale.order": ["date_order"],
        "product.product": ["product_tmpl_id"],
        "product.template": ["categ_id"],
        "product.category": ["parent_id", "parent_path"],
    }

    project_id = fields.Many2one("project.project", string="Construction Site", readonly=True)
    task_id = fields.Many2one("project.task", string="Main Task", readonly=True)
    product_id = fields.Many2one("product.product", string="Contract Product", readonly=True)
    product_categ_id = fields.Many2one(
        "product.category", string="Product Category", readonly=True)
    product_parent_categ_id = fields.Many2one(
        "product.category", string="Parent Category", readonly=True)
    product_root_categ_id = fields.Many2one(
        "product.category", string="Root Category", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    user_id = fields.Many2one("res.users", string="Project Manager", readonly=True)
    stage_id = fields.Many2one("project.project.stage", string="Project Stage", readonly=True)
    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    date = fields.Date(string="Contract Date", readonly=True)

    planned_revenue = fields.Monetary(string="Planned Revenue", readonly=True)
    contracted = fields.Monetary(string="Contracted (Estimate)", readonly=True)
    contract_value = fields.Monetary(string="Contract Value", readonly=True)
    executed = fields.Monetary(string="Executed", readonly=True)
    revenue = fields.Monetary(string="Invoiced", readonly=True)
    earned_value = fields.Monetary(string="Earned Value", readonly=True)
    progress = fields.Float(string="Progress", readonly=True, aggregator=None)
    planned_cost = fields.Monetary(string="Planned Cost", readonly=True)
    cost = fields.Monetary(string="Actual Cost", readonly=True)
    estimated_cost = fields.Monetary(string="Estimated Cost at Completion", readonly=True)
    planned_margin = fields.Monetary(string="Planned Margin", readonly=True)
    margin = fields.Monetary(string="Actual Margin", readonly=True)
    forecast_margin = fields.Monetary(string="Forecast Margin at Completion", readonly=True)

    employee_cost = fields.Monetary(string="Labour Cost", readonly=True)
    equipment_cost = fields.Monetary(string="Equipment Cost", readonly=True)
    transport_cost = fields.Monetary(string="Transport Cost", readonly=True)
    subcontracting_cost = fields.Monetary(string="Subcontracting Cost", readonly=True)
    material_cost = fields.Monetary(string="Material Cost", readonly=True)

    _cost_categories = ("employee", "equipment", "transport", "subcontracting", "material")

    def _category_columns(self):
        task_fields = self.env["project.task"]._fields
        return ",\n                ".join(
            f"-SUM(t.{category}_cost_company) AS {category}_cost"
            if f"{category}_cost_company" in task_fields
            else f"0.0 AS {category}_cost"
            for category in self._cost_categories
        )

    def _progress_join(self):
        """Contracted and executed per main task; overridden by the estimates module."""
        return """
            LEFT JOIN (
                SELECT NULL::integer AS task_id,
                       0.0::numeric AS contracted,
                       0.0::numeric AS executed
                WHERE FALSE
            ) progress ON progress.task_id = r.id
        """

    @property
    def _table_query(self):
        return f"""
            SELECT m.*,
                   {self._estimated_cost_sql()} AS estimated_cost,
                   m.contract_value - m.planned_cost AS planned_margin,
                   m.earned_value - m.cost AS margin,
                   m.contract_value - {self._estimated_cost_sql()} AS forecast_margin
            FROM (
                SELECT b.*,
                       CASE WHEN b.contracted > 0 THEN b.contracted
                            ELSE b.planned_revenue END AS contract_value,
                       LEAST(CASE
                           WHEN b.contracted > 0 THEN b.executed / b.contracted
                           WHEN b.planned_revenue > 0 THEN b.revenue / b.planned_revenue
                           ELSE 0.0
                       END, 1.0) AS progress,
                       CASE WHEN b.contracted > 0 THEN b.executed
                            ELSE b.revenue END AS earned_value
                FROM ({self._base_query()}) b
            ) m
        """

    def _estimated_cost_sql(self):
        return ("(CASE WHEN m.progress > 0 THEN GREATEST(m.cost / m.progress, m.cost)"
                " ELSE GREATEST(m.planned_cost, m.cost) END)")

    def _base_query(self):
        categories = ", ".join(
            f"COALESCE(sub.{c}_cost, 0.0) AS {c}_cost" for c in self._cost_categories)
        return f"""
            WITH RECURSIVE tree AS (
                SELECT t.id AS task_id, t.id AS root_id
                FROM project_task t
                WHERE t.parent_id IS NULL AND t.is_construction_site
                UNION ALL
                SELECT child.id, tree.root_id
                FROM project_task child
                JOIN tree ON child.parent_id = tree.task_id
            )
            SELECT
                r.id AS id,
                r.project_id,
                r.id AS task_id,
                sol.product_id,
                pt.categ_id AS product_categ_id,
                COALESCE(categ.parent_id, categ.id) AS product_parent_categ_id,
                SPLIT_PART(categ.parent_path, '/', 1)::integer AS product_root_categ_id,
                p.partner_id,
                p.user_id,
                p.stage_id,
                COALESCE(p.company_id, r.company_id) AS company_id,
                r.company_currency_id AS currency_id,
                COALESCE(so.date_order::date, p.date_start, r.create_date::date) AS date,
                {self._site_state_sql()} AS site_state,
                r.planned_revenue_company AS planned_revenue,
                r.revenue_company AS revenue,
                -r.planned_cost_company AS planned_cost,
                -r.cost_company AS cost,
                COALESCE(progress.contracted, 0.0) AS contracted,
                COALESCE(progress.executed, 0.0) AS executed,
                {categories}
            FROM project_task r
            JOIN project_project p ON p.id = r.project_id
            LEFT JOIN sale_order_line sol ON sol.id = r.sale_line_id
            LEFT JOIN sale_order so ON so.id = sol.order_id
            LEFT JOIN product_product pp ON pp.id = sol.product_id
            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN product_category categ ON categ.id = pt.categ_id
            LEFT JOIN (
                SELECT tree.root_id,
                {self._category_columns()}
                FROM tree
                JOIN project_task t ON t.id = tree.task_id
                GROUP BY tree.root_id
            ) sub ON sub.root_id = r.id
            {self._progress_join()}
            {self._site_closing_join()}
            WHERE r.parent_id IS NULL AND r.is_construction_site
        """
