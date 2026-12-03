# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

COST_TYPES = [
    ("material", "Materials"),
    ("employee", "Labour"),
    ("equipment", "Equipment"),
    ("transport", "Transport"),
    ("subcontracting", "Subcontracting"),
    ("other", "Other Costs"),
    ("none", "Without Cost Lines"),
]


class ProjectTaskCostProductReport(models.Model):
    """Profitability of the construction sites by the products used in the tasks: one row
    per resource line (material, labour, equipment, transport, subcontracting). A cost type
    without product (equipment, transport, labour without a product) stays in the report,
    without product.

    * costs: planned and actual, positive, in the company currency; every line is counted
      once, there is no double counting of subtasks;
    * revenue: the contract value and the invoiced revenue of the main task are split over
      the cost lines of its whole task tree, in proportion to their planned cost. A main task
      with revenue but without planned cost keeps its revenue on one row „Without Cost Lines”.

    Each resource module adds its lines with ``_cost_parts()``.
    """

    _name = "project.task.cost.product.report"
    _description = "Construction Site Profitability"
    _auto = False
    _rec_name = "product_id"
    _order = "project_id, task_id, cost_type"

    cost_type = fields.Selection(COST_TYPES, string="Cost Type", readonly=True)
    project_id = fields.Many2one("project.project", string="Project", readonly=True)
    task_id = fields.Many2one("project.task", string="Task", readonly=True)
    sale_order_id = fields.Many2one(
        "sale.order", string="Contract", readonly=True,
        help="Sale order of the contract line of the main task: the part of the site sold by it.")
    root_task_id = fields.Many2one(
        "project.task", string="Main Task", readonly=True,
        help="Top task of the tree: its revenue is split over the cost lines of the tree.")
    product_id = fields.Many2one("product.product", string="Product", readonly=True)
    product_categ_id = fields.Many2one("product.category", string="Product Category", readonly=True)
    product_parent_categ_id = fields.Many2one(
        "product.category", string="Parent Product Category", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    vendor_id = fields.Many2one(
        "res.partner", string="Subcontractor / Supplier", readonly=True,
        help="Subcontractor of the subcontracting line (its purchase order), supplier of the vendor bill.")
    user_id = fields.Many2one("res.users", string="Project Manager", readonly=True)
    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    date = fields.Date(string="Planned Date", readonly=True)
    planned_qty = fields.Float(string="Planned Qty", readonly=True)
    effective_qty = fields.Float(string="Actual Qty", readonly=True)
    planned_cost = fields.Monetary(string="Planned Cost", readonly=True)
    effective_cost = fields.Monetary(string="Actual Cost", readonly=True)
    variance = fields.Monetary(
        string="Variance", readonly=True, help="Actual cost minus planned cost: positive is an overrun.")
    planned_revenue = fields.Monetary(
        string="Contract Value", readonly=True,
        help="Contract value of the main task, split over its cost lines by planned cost.")
    revenue = fields.Monetary(
        string="Invoiced", readonly=True,
        help="Invoiced revenue of the main task, split over its cost lines by planned cost.")
    planned_margin = fields.Monetary(string="Planned Margin", readonly=True)
    margin = fields.Monetary(string="Actual Margin", readonly=True, help="Invoiced minus actual cost.")

    @property
    def _table_sql(self):
        # the costs come from several resource tables, not all known in _depends
        self.env.flush_all()
        return super()._table_sql

    def _cost_part(self, cost_type, table, product="l.product_id", planned_qty="l.planned_qty",
                   effective_qty="l.effective_qty", planned_cost="l.planned_cost_company",
                   effective_cost="l.effective_cost_company", date="l.planned_date",
                   categ="l.product_categ_id", parent_categ="l.product_parent_categ_id",
                   vendor="NULL::integer", joins=""):
        """SQL of the lines of one resource table; costs are stored negative on the lines.
        The category is the one kept on the line (``construction.site.product.category.snapshot``);
        ``vendor`` is the subcontractor or supplier, read through ``joins``."""
        index = [key for key, _label in COST_TYPES].index(cost_type)
        return f"""
            SELECT l.id * {len(COST_TYPES)} + {index} AS id,
                   '{cost_type}' AS cost_type,
                   l.task_id,
                   t.project_id,
                   {product} AS product_id,
                   COALESCE({planned_qty}, 0.0) AS planned_qty,
                   COALESCE({effective_qty}, 0.0) AS effective_qty,
                   -COALESCE({planned_cost}, 0.0) AS planned_cost,
                   -COALESCE({effective_cost}, 0.0) AS effective_cost,
                   {date} AS date,
                   {categ} AS product_categ_id,
                   {parent_categ} AS product_parent_categ_id,
                   {vendor} AS vendor_id
            FROM {table} l
            JOIN project_task t ON t.id = l.task_id
            {joins}
            WHERE t.is_construction_site
        """

    def _cost_parts(self):
        """One SQL per resource table: the extension point of the resource modules."""
        return [self._cost_part(
            "material", "project_task_product", effective_qty="l.received_qty",
            planned_cost="l.material_planned_cost_company", effective_cost="l.material_cost_company",
        ), *self._other_cost_parts()]

    def _resource_products_sql(self):
        """Products of the task already counted by a resource line: their vendor bills are
        not other costs."""
        sql = "SELECT tp.product_id FROM project_task_product tp WHERE tp.task_id = aml.task_id"
        if "project.task.subcontracting" in self.env:
            sql += (" UNION SELECT ts.product_id FROM project_task_subcontracting ts"
                    " WHERE ts.task_id = aml.task_id")
        return sql

    def _other_cost_parts(self):
        """Other costs: the planned extra cost of the task and the vendor bill lines on the
        task for products that are not among its resource lines."""
        size = len(COST_TYPES)
        index = [key for key, _label in COST_TYPES].index("other")
        return [f"""
            SELECT aml.id * {size} + {index} AS id,
                   'other' AS cost_type,
                   aml.task_id,
                   t.project_id,
                   aml.product_id,
                   0.0 AS planned_qty,
                   COALESCE(aml.quantity, 0.0) AS effective_qty,
                   0.0 AS planned_cost,
                   aml.balance AS effective_cost,
                   aml.date,
                   aml.product_categ_id,
                   aml.product_parent_categ_id,
                   aml.partner_id AS vendor_id
            FROM account_move_line aml
            JOIN account_move move ON move.id = aml.move_id
            JOIN project_task t ON t.id = aml.task_id
            WHERE t.is_construction_site
              AND move.state = 'posted'
              AND move.move_type IN ('in_invoice', 'in_refund', 'in_receipt')
              AND aml.display_type = 'product'
              AND (aml.product_id IS NULL OR aml.product_id NOT IN ({self._resource_products_sql()}))
        """, f"""
            SELECT -(t.id * {size} + {index}) AS id,
                   'other' AS cost_type,
                   t.id AS task_id,
                   t.project_id,
                   NULL::integer AS product_id,
                   0.0 AS planned_qty,
                   0.0 AS effective_qty,
                   t.planned_extra_cost_company AS planned_cost,
                   0.0 AS effective_cost,
                   NULL::date AS date,
                   NULL::integer AS product_categ_id,
                   NULL::integer AS product_parent_categ_id,
                   NULL::integer AS vendor_id
            FROM project_task t
            WHERE t.is_construction_site AND COALESCE(t.planned_extra_cost_company, 0.0) <> 0
        """]

    @property
    def _table_query(self):
        union = " UNION ALL ".join(self._cost_parts())
        none_id = len(COST_TYPES) - 1
        return f"""
            WITH RECURSIVE tree AS (
                SELECT t.id AS task_id, t.id AS root_id
                FROM project_task t
                WHERE t.parent_id IS NULL AND t.is_construction_site
                UNION ALL
                SELECT child.id, tree.root_id
                FROM project_task child
                JOIN tree ON child.parent_id = tree.task_id
            ),
            shares AS (
                SELECT l.*, tree.root_id,
                       SUM(l.planned_cost) OVER (PARTITION BY tree.root_id) AS root_planned_cost
                FROM ({union}) l
                JOIN tree ON tree.task_id = l.task_id
            ),
            lines AS (
                SELECT s.id, s.cost_type, s.task_id, s.project_id, s.product_id, s.planned_qty,
                       s.effective_qty, s.planned_cost, s.effective_cost, s.date, s.root_id,
                       s.product_categ_id, s.product_parent_categ_id, s.vendor_id,
                       rsol.order_id AS sale_order_id,
                       CASE WHEN s.root_planned_cost > 0
                            THEN COALESCE(r.planned_revenue_company, 0.0) * s.planned_cost / s.root_planned_cost
                            ELSE 0.0 END AS planned_revenue,
                       CASE WHEN s.root_planned_cost > 0
                            THEN COALESCE(r.revenue_company, 0.0) * s.planned_cost / s.root_planned_cost
                            ELSE 0.0 END AS revenue
                FROM shares s
                JOIN project_task r ON r.id = s.root_id
                LEFT JOIN sale_order_line rsol ON rsol.id = r.sale_line_id
                UNION ALL
                SELECT r.id * {len(COST_TYPES)} + {none_id}, 'none', r.id, r.project_id, NULL::integer,
                       0.0, 0.0, 0.0, 0.0, NULL::date, r.id, NULL::integer, NULL::integer, NULL::integer,
                       (SELECT sol.order_id FROM sale_order_line sol WHERE sol.id = r.sale_line_id),
                       COALESCE(r.planned_revenue_company, 0.0), COALESCE(r.revenue_company, 0.0)
                FROM project_task r
                WHERE r.parent_id IS NULL AND r.is_construction_site
                  AND (COALESCE(r.planned_revenue_company, 0.0) <> 0 OR COALESCE(r.revenue_company, 0.0) <> 0)
                  AND NOT EXISTS (
                      SELECT 1 FROM shares s WHERE s.root_id = r.id AND s.root_planned_cost > 0)
            )
            SELECT c.id, c.cost_type, c.task_id, c.project_id, c.product_id, c.planned_qty,
                   c.effective_qty, c.planned_cost, c.effective_cost, c.date,
                   c.root_id AS root_task_id,
                   c.planned_revenue,
                   c.revenue,
                   c.effective_cost - c.planned_cost AS variance,
                   c.planned_revenue - c.planned_cost AS planned_margin,
                   c.revenue - c.effective_cost AS margin,
                   c.product_categ_id,
                   c.product_parent_categ_id,
                   c.vendor_id,
                   c.sale_order_id,
                   p.partner_id,
                   p.user_id,
                   COALESCE(p.company_id, t.company_id) AS company_id,
                   -- a task without company has its company figures in the current company's currency
                   COALESCE(company.currency_id, {self.env.company.currency_id.id}) AS currency_id
            FROM lines c
            JOIN project_task t ON t.id = c.task_id
            JOIN project_project p ON p.id = c.project_id
            LEFT JOIN res_company company ON company.id = COALESCE(p.company_id, t.company_id)
        """
