# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ConstructionSiteProductProfitabilityReport(models.Model):
    """Profitabilitatea pe produsul părinte, în moneda companiei.

    Un rând pe task principal al unui șantier. Task-ul principal provine din
    linia de contract (comanda de vânzare), deci produsul liniei este
    „produsul părinte”; materialele și resursele sunt pe task și sub-task-uri.

    * venitul și costul total vin de pe task-ul principal, care include deja
      sub-task-urile;
    * costurile pe categorii se adună pe tot sub-arborele de task-uri;
    * costurile sunt pozitive;
    * marja realizată = valoare realizată − cost, unde valoarea realizată este
      executatul din situațiile de lucrări (dacă există devize) sau facturatul;
    * marja estimată la final = valoare contract − cost / progres.

    Contractatul și executatul pe task vin din
    `construction_site_dashboard_work_statement` prin `_progress_join()`.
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

    project_id = fields.Many2one("project.project", string="Șantier", readonly=True)
    task_id = fields.Many2one("project.task", string="Task principal", readonly=True)
    product_id = fields.Many2one("product.product", string="Produs părinte", readonly=True)
    product_categ_id = fields.Many2one(
        "product.category", string="Categorie produs", readonly=True)
    product_parent_categ_id = fields.Many2one(
        "product.category", string="Categorie părinte", readonly=True)
    product_root_categ_id = fields.Many2one(
        "product.category", string="Categorie principală", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Client", readonly=True)
    user_id = fields.Many2one("res.users", string="Manager proiect", readonly=True)
    stage_id = fields.Many2one("project.project.stage", string="Etapă proiect", readonly=True)
    company_id = fields.Many2one("res.company", string="Companie", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Monedă", readonly=True)
    date = fields.Date(string="Data contract", readonly=True)

    planned_revenue = fields.Monetary(string="Venit planificat", readonly=True)
    contracted = fields.Monetary(string="Contractat (deviz)", readonly=True)
    contract_value = fields.Monetary(string="Valoare contract", readonly=True)
    executed = fields.Monetary(string="Executat", readonly=True)
    revenue = fields.Monetary(string="Facturat", readonly=True)
    earned_value = fields.Monetary(string="Valoare realizată", readonly=True)
    progress = fields.Float(string="Progres", readonly=True, aggregator=None)
    planned_cost = fields.Monetary(string="Cost planificat", readonly=True)
    cost = fields.Monetary(string="Cost realizat", readonly=True)
    estimated_cost = fields.Monetary(string="Cost estimat la final", readonly=True)
    planned_margin = fields.Monetary(string="Marjă planificată", readonly=True)
    margin = fields.Monetary(string="Marjă realizată", readonly=True)
    forecast_margin = fields.Monetary(string="Marjă estimată la final", readonly=True)

    employee_cost = fields.Monetary(string="Cost manoperă", readonly=True)
    equipment_cost = fields.Monetary(string="Cost utilaje", readonly=True)
    transport_cost = fields.Monetary(string="Cost transport", readonly=True)
    subcontracting_cost = fields.Monetary(string="Cost subcontractare", readonly=True)
    material_cost = fields.Monetary(string="Cost materiale", readonly=True)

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
        """Contractat și executat pe task principal; suprascris de modulul de devize."""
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
