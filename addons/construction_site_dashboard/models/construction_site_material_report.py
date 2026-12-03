# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

STATUS_SELECTION = [
    ("0_not_ordered", "Not Ordered"),
    ("1_partial", "Partially Ordered"),
    ("2_to_receive", "To Receive"),
    ("3_received", "Received"),
]


class ConstructionSiteMaterialReport(models.Model):
    """Material supply status: one row per material planned on a task.

    Values are in company currency, at the planned unit cost
    (planned cost / planned quantity), so that they can be summed across
    materials with different units of measure.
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
            "material_cost_company", "company_id", "product_categ_id",
        ],
        "project.task": ["project_id", "company_id", "company_currency_id", "is_construction_site"],
        "project.project": ["partner_id", "user_id", "company_id", "active"],
    }

    project_id = fields.Many2one("project.project", string="Construction Site", readonly=True)
    task_id = fields.Many2one("project.task", string="Task", readonly=True)
    product_id = fields.Many2one("product.product", string="Material", readonly=True)
    product_categ_id = fields.Many2one("product.category", string="Category", readonly=True)
    uom_id = fields.Many2one("uom.uom", string="UoM", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    user_id = fields.Many2one("res.users", string="Project Manager", readonly=True)
    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)
    planned_date = fields.Date(string="Needed By", readonly=True)

    planned_qty = fields.Float(string="Planned Qty", readonly=True)
    purchase_qty = fields.Float(string="Ordered Qty", readonly=True)
    received_qty = fields.Float(string="Received Qty", readonly=True)
    consumed_qty = fields.Float(string="Consumed Qty", readonly=True)

    planned_value = fields.Monetary(string="Planned Value", readonly=True)
    ordered_value = fields.Monetary(string="Ordered Value", readonly=True)
    received_value = fields.Monetary(string="Received Value", readonly=True)
    consumed_value = fields.Monetary(string="Consumed Cost", readonly=True)
    to_order_value = fields.Monetary(string="To Order", readonly=True)
    to_receive_value = fields.Monetary(string="To Receive", readonly=True)

    status = fields.Selection(STATUS_SELECTION, string="Status", readonly=True)
    is_late = fields.Boolean(string="Is Late", readonly=True)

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
                       tp.product_categ_id,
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
                {self._site_closing_join()}
                WHERE t.is_construction_site
            ) m
        """
