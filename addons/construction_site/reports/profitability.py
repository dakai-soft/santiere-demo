from odoo import fields, models
from odoo import tools


class ProjectProfitability(models.Model):
    _name = "project.task.revenu.report"
    _description = "Revenu report"
    _auto = False

    project_id = fields.Many2one("project.project")
    task_id = fields.Many2one("project.task")
    parent_id = fields.Many2one("project.task")
    project_manager_id = fields.Many2one("res.users")
    partner_id = fields.Many2one("res.partner", string="Customer")
    # Produsul din linia de contract (comanda de vânzare) a task-ului; pentru un
    # sub-task, cel al task-ului părinte.
    product_id = fields.Many2one("product.product", string="Product")
    product_categ_id = fields.Many2one("product.category", string="Product Category")
    product_parent_categ_id = fields.Many2one("product.category", string="Parent Product Category")
    assigned_users = fields.Char()
    purchase_users = fields.Char()
    stock_users = fields.Char()

    planned_revenue = fields.Float()
    real_revenue = fields.Float()
    future_revenue = fields.Float()
    
    planned_cost = fields.Float()
    real_cost = fields.Float()
    future_cost = fields.Float()

    planned_profit = fields.Float()
    real_profit = fields.Float()

    employee_cost = fields.Float()
    subcontracting_cost = fields.Float()
    equipment_cost = fields.Float()
    transport_cost = fields.Float()
    material_cost = fields.Float()

    currency_id = fields.Many2one("res.currency")
    company_id = fields.Many2one("res.company")
    company_currency_id = fields.Many2one("res.currency", string="Company Currency")

    # Company-currency (e.g. RON) figures: the same amounts converted to the
    # company currency so the report can be aggregated across projects that use
    # different currencies (the project-currency columns above must not be
    # summed across currencies).
    planned_revenue_company = fields.Monetary(currency_field="company_currency_id", string="Planned Revenue (Company)")
    real_revenue_company = fields.Monetary(currency_field="company_currency_id", string="Revenue (Company)")
    planned_cost_company = fields.Monetary(currency_field="company_currency_id", string="Planned Cost (Company)")
    real_cost_company = fields.Monetary(currency_field="company_currency_id", string="Cost (Company)")
    planned_profit_company = fields.Monetary(currency_field="company_currency_id", string="Planned Profit (Company)")
    real_profit_company = fields.Monetary(currency_field="company_currency_id", string="Profit (Company)")
    employee_cost_company = fields.Monetary(currency_field="company_currency_id", string="Employee Cost (Company)")
    subcontracting_cost_company = fields.Monetary(currency_field="company_currency_id", string="Subcontracting Cost (Company)")
    equipment_cost_company = fields.Monetary(currency_field="company_currency_id", string="Equipment Cost (Company)")
    transport_cost_company = fields.Monetary(currency_field="company_currency_id", string="Transport Cost (Company)")
    material_cost_company = fields.Monetary(currency_field="company_currency_id", string="Material Cost (Company)")

    # Costurile pe resurse sunt definite de modulele opționale (employee,
    # equipment, transport, subcontracting): coloana lipsește din
    # project_task dacă modulul nu e instalat.
    _optional_cost_fields = (
        "employee_cost", "subcontracting_cost", "equipment_cost", "transport_cost",
        "employee_cost_company", "subcontracting_cost_company",
        "equipment_cost_company", "transport_cost_company",
    )

    def _optional_cost_columns(self):
        task_fields = self.env["project.task"]._fields
        return {
            fname: f"t.{fname}" if fname in task_fields else "0.0"
            for fname in self._optional_cost_fields
        }

    def _select(self):
        return """
    SELECT
        t.id as id,
        p.id as project_id,
        t.id as task_id,
        t.parent_id as parent_id,
        p.company_id as company_id,
        p.user_id as project_manager_id,
        p.partner_id as partner_id,
        sol.product_id as product_id,
        ptmpl.categ_id as product_categ_id,
        COALESCE(pcat.parent_id, pcat.id) as product_parent_categ_id,
        p.currency_id as currency_id,
        t.company_currency_id as company_currency_id,

        -- Concat Task Userii
        array_to_string(array_agg(
            DISTINCT upt.name
            ), ', ', '') as assigned_users,
            
        -- Concat Purchase Userii
        array_to_string(array_agg(
            prp.name
            ), ', ', '') as purchase_users,

        -- Concat Stock Userii
        array_to_string(array_agg(
            srp.name
            ), ', ', '') as stock_users,

       -- Show Revenu
       t.planned_revenue as planned_revenue,
       t.revenue as real_revenue,
       (CASE WHEN t.revenue < t.planned_revenue
            THEN t.planned_revenue - t.revenue
            ELSE 0
       END) as future_revenue,

       -- Show Cost
       t.planned_cost as planned_cost,
       t.cost as real_cost,
       (CASE WHEN t.cost < t.planned_cost
            THEN t.planned_cost - t.cost
            ELSE 0
       END) as future_cost,

       (t.planned_revenue + t.planned_cost) as planned_profit,
       (t.revenue + t.cost) as real_profit,
       {employee_cost} as employee_cost,
       {subcontracting_cost} as subcontracting_cost,
       {equipment_cost} as equipment_cost,
       {transport_cost} as transport_cost,
       t.material_cost as material_cost,

       -- Company-currency (RON) figures, aggregatable across project currencies
       t.planned_revenue_company as planned_revenue_company,
       t.revenue_company as real_revenue_company,
       t.planned_cost_company as planned_cost_company,
       t.cost_company as real_cost_company,
       (t.planned_revenue_company + t.planned_cost_company) as planned_profit_company,
       (t.revenue_company + t.cost_company) as real_profit_company,
       {employee_cost_company} as employee_cost_company,
       {subcontracting_cost_company} as subcontracting_cost_company,
       {equipment_cost_company} as equipment_cost_company,
       {transport_cost_company} as transport_cost_company,
       t.material_cost_company as material_cost_company
       -- TODO: ceva calcule de randament ar fi utile: real_profit/planned_profit ar trebui sa fie >= 1

    """.format(**self._optional_cost_columns())

    def _from(self):
        return """
    FROM project_task t
        LEFT JOIN project_project p on (t.project_id=p.id)

        -- Produsul liniei de contract (al task-ului sau al părintelui)
        LEFT JOIN project_task pt_parent on (pt_parent.id=t.parent_id)
        LEFT JOIN sale_order_line sol on (sol.id=COALESCE(t.sale_line_id, pt_parent.sale_line_id))
        LEFT JOIN product_product prod on (prod.id=sol.product_id)
        LEFT JOIN product_template ptmpl on (ptmpl.id=prod.product_tmpl_id)
        LEFT JOIN product_category pcat on (pcat.id=ptmpl.categ_id)

        -- Concat Task Useri
        LEFT JOIN project_task_user_rel ptur on (t.id=ptur.task_id)
        LEFT JOIN res_users ru on (ru.id=ptur.user_id)
        LEFT JOIN res_partner upt on (ru.partner_id=upt.id)

        -- Concat Stock Useri
        LEFT JOIN stock_project_inform spi on (p.id=spi.project_project_id)
        LEFT JOIN res_users sru on (sru.id=spi.res_users_id)
        LEFT JOIN res_partner srp on (sru.partner_id=srp.id)

        -- Concat Purchase Useri
        LEFT JOIN purchase_project_inform ppi on (p.id=ppi.project_project_id)
        LEFT JOIN res_users pru on (pru.id=ppi.res_users_id)
        LEFT JOIN res_partner prp on (pru.partner_id=prp.id)
    """

    def _where(self):
        return """ WHERE t.is_construction_site = TRUE """

    def _groupby(self):
        return (" GROUP BY t.id, p.id, p.currency_id, p.company_id, t.company_currency_id, p.partner_id,"
                " sol.product_id, ptmpl.categ_id, pcat.parent_id, pcat.id")

    @property
    def _table_query(self):
        return '%s %s %s %s' % (self._select(), self._from(), self._where(), self._groupby())
