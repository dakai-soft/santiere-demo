# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

STATUS_SELECTION = [
    ("0_not_ordered", "Necomandat"),
    ("1_partial", "Comandat parțial"),
    ("2_to_receive", "De recepționat"),
    ("3_received", "Recepționat"),
]


class ConstructionSiteMaterialReport(models.Model):
    """Starea aprovizionării cu materiale: un rând pe material planificat pe task.

    Valorile sunt în moneda companiei, la costul unitar planificat
    (cost planificat / cantitate planificată), ca să poată fi adunate între
    materiale cu unități de măsură diferite.
    """

    _name = "construction.site.material.report"
    _inherit = "construction.site.state.mixin"
    _description = "Construction Site Material Supply"
    _auto = False
    _rec_name = "product_id"
    _order = "status, to_receive_value desc"
    _depends = {
        "project.task.product": [
            "task_id", "product_id", "uom_id", "planned_date", "planned_qty", "purchase_qty",
            "received_qty", "consumed_qty", "material_planned_cost_company",
            "material_cost_company", "company_id",
        ],
        "project.task": ["project_id", "company_id", "company_currency_id", "is_construction_site"],
        "project.project": ["partner_id", "user_id", "company_id", "active"],
        "product.product": ["product_tmpl_id"],
        "product.template": ["categ_id"],
    }

    project_id = fields.Many2one("project.project", string="Șantier", readonly=True)
    task_id = fields.Many2one("project.task", string="Task", readonly=True)
    product_id = fields.Many2one("product.product", string="Material", readonly=True)
    product_categ_id = fields.Many2one("product.category", string="Categorie", readonly=True)
    uom_id = fields.Many2one("uom.uom", string="UM", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Client", readonly=True)
    user_id = fields.Many2one("res.users", string="Manager proiect", readonly=True)
    company_id = fields.Many2one("res.company", string="Companie", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Monedă", readonly=True)
    planned_date = fields.Date(string="Necesar la", readonly=True)

    planned_qty = fields.Float(string="Cant. planificată", readonly=True)
    purchase_qty = fields.Float(string="Cant. comandată", readonly=True)
    received_qty = fields.Float(string="Cant. recepționată", readonly=True)
    consumed_qty = fields.Float(string="Cant. consumată", readonly=True)

    planned_value = fields.Monetary(string="Valoare planificată", readonly=True)
    ordered_value = fields.Monetary(string="Valoare comandată", readonly=True)
    received_value = fields.Monetary(string="Valoare recepționată", readonly=True)
    consumed_value = fields.Monetary(string="Cost consumat", readonly=True)
    to_order_value = fields.Monetary(string="De comandat", readonly=True)
    to_receive_value = fields.Monetary(string="De recepționat", readonly=True)

    status = fields.Selection(STATUS_SELECTION, string="Stare", readonly=True)
    is_late = fields.Boolean(string="Întârziat", readonly=True)

    @property
    def _table_query(self):
        return f"""
            SELECT m.*,
                   m.purchase_qty * m.unit_cost AS ordered_value,
                   m.received_qty * m.unit_cost AS received_value,
                   GREATEST(m.planned_qty - m.purchase_qty, 0.0) * m.unit_cost AS to_order_value,
                   GREATEST(m.purchase_qty - m.received_qty, 0.0) * m.unit_cost AS to_receive_value,
                   CASE
                       WHEN m.purchase_qty <= 0 THEN '0_not_ordered'
                       WHEN m.received_qty >= GREATEST(m.planned_qty, m.purchase_qty) THEN '3_received'
                       WHEN m.purchase_qty < m.planned_qty THEN '1_partial'
                       ELSE '2_to_receive'
                   END AS status,
                   (m.planned_date < CURRENT_DATE AND m.received_qty < m.planned_qty) AS is_late
            FROM (
                SELECT tp.id AS id,
                       t.project_id,
                       tp.task_id,
                       tp.product_id,
                       pt.categ_id AS product_categ_id,
                       tp.uom_id,
                       p.partner_id,
                       p.user_id,
                       COALESCE(p.company_id, t.company_id) AS company_id,
                       t.company_currency_id AS currency_id,
                       tp.planned_date,
                       {self._site_state_sql()} AS site_state,
                       COALESCE(tp.planned_qty, 0.0) AS planned_qty,
                       COALESCE(tp.purchase_qty, 0.0) AS purchase_qty,
                       COALESCE(tp.received_qty, 0.0) AS received_qty,
                       COALESCE(tp.consumed_qty, 0.0) AS consumed_qty,
                       ABS(COALESCE(tp.material_planned_cost_company, 0.0)) AS planned_value,
                       ABS(COALESCE(tp.material_cost_company, 0.0)) AS consumed_value,
                       CASE WHEN tp.planned_qty > 0
                            THEN ABS(COALESCE(tp.material_planned_cost_company, 0.0)) / tp.planned_qty
                            ELSE 0.0 END AS unit_cost
                FROM project_task_product tp
                JOIN project_task t ON t.id = tp.task_id
                JOIN project_project p ON p.id = t.project_id
                LEFT JOIN product_product pp ON pp.id = tp.product_id
                LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                {self._site_closing_join()}
                WHERE t.is_construction_site
            ) m
        """
