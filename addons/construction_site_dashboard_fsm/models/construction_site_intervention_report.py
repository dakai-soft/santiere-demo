# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ConstructionSiteInterventionReport(models.Model):
    """Intervențiile de după recepție, în moneda companiei.

    Intervenție = task al unui șantier devenit proiect Field Service, creat după
    data recepției (închiderea șantierului). „În garanție” e bifa nativă
    *Under Warranty* a task-ului.

    * cost = pontajele task-ului (liniile analitice);
    * facturat = liniile de venit ale facturilor de client postate, legate de task.
    """

    _name = "construction.site.intervention.report"
    _inherit = "construction.site.state.mixin"
    _description = "Construction Site Interventions"
    _auto = False
    _rec_name = "task_id"
    _order = "date desc"

    task_id = fields.Many2one("project.task", string="Intervenție", readonly=True)
    project_id = fields.Many2one("project.project", string="Șantier", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Client", readonly=True)
    user_id = fields.Many2one("res.users", string="Manager șantier", readonly=True)
    company_id = fields.Many2one("res.company", string="Companie", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Monedă", readonly=True)
    date = fields.Date(string="Data", readonly=True)
    under_warranty = fields.Boolean(string="În garanție", readonly=True)
    billing = fields.Selection(
        [("warranty", "În garanție"), ("billable", "Facturabilă")],
        string="Facturare", readonly=True, help="Din bifa Under Warranty a intervenției.")
    task_state = fields.Selection(
        [("open", "În lucru"), ("done", "Finalizată"), ("canceled", "Anulată")],
        string="Stare intervenție", readonly=True)
    hours = fields.Float(string="Ore", readonly=True)
    cost = fields.Monetary(string="Cost", readonly=True)
    revenue = fields.Monetary(string="Facturat", readonly=True)
    margin = fields.Monetary(string="Marjă", readonly=True)

    @property
    def _table_query(self):
        return f"""
            SELECT t.id AS id,
                   t.id AS task_id,
                   p.id AS project_id,
                   COALESCE(t.partner_id, p.partner_id) AS partner_id,
                   p.user_id,
                   c.id AS company_id,
                   c.currency_id,
                   COALESCE(t.planned_date_begin, t.date_deadline, t.create_date)::date AS date,
                   COALESCE(t.under_warranty, FALSE) AS under_warranty,
                   CASE WHEN t.under_warranty THEN 'warranty' ELSE 'billable' END AS billing,
                   CASE WHEN t.state = '1_done' THEN 'done'
                        WHEN t.state = '1_canceled' THEN 'canceled'
                        ELSE 'open' END AS task_state,
                   COALESCE(t.effective_hours, 0.0) AS hours,
                   COALESCE(cost.amount, 0.0) AS cost,
                   COALESCE(inv.amount, 0.0) AS revenue,
                   COALESCE(inv.amount, 0.0) - COALESCE(cost.amount, 0.0) AS margin,
                   {self._site_state_sql()} AS site_state
            FROM project_task t
            JOIN project_project p ON p.id = t.project_id
            JOIN res_company c ON c.id = COALESCE(t.company_id, p.company_id, {self.env.company.id})
            {self._site_closing_join()}
            LEFT JOIN (
                SELECT aal.task_id, SUM(-aal.amount) AS amount
                FROM account_analytic_line aal
                WHERE aal.task_id IS NOT NULL AND aal.amount < 0
                GROUP BY aal.task_id
            ) cost ON cost.task_id = t.id
            LEFT JOIN (
                SELECT aml.task_id, SUM(-aml.balance) AS amount
                FROM account_move_line aml
                JOIN account_move am ON am.id = aml.move_id
                JOIN account_account acc ON acc.id = aml.account_id
                WHERE am.state = 'posted' AND am.move_type IN ('out_invoice', 'out_refund')
                  AND acc.account_type IN ('income', 'income_other')
                GROUP BY aml.task_id
            ) inv ON inv.task_id = t.id
            WHERE p.is_construction_site AND p.is_fsm
              AND closing.closed_date IS NOT NULL
              AND t.create_date::date >= closing.closed_date
        """
