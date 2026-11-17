# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ConstructionSiteCashReport(models.Model):
    """Fluxul de numerar al șantierelor, pe zile, în moneda companiei.

    Fiecare rând are o singură măsură completată:

    * `planned_in` / `planned_out`: liniile de buget (venit / cost), la data planificată;
    * `invoiced_in`: liniile de venit ale facturilor de client postate, legate de task-uri;
    * `paid_in`: încasările acestor facturi, la data reconcilierii, fără TVA
      (partea proiectului din fiecare încasare = venitul proiectului / totalul facturii);
    * `actual_out`: costurile realizate din liniile analitice ale proiectului, cu
      categoria stabilită ca în raportul Cash Flow (`_invoiced_category_sql`).

    Sumele din moneda proiectului se convertesc la cursul companiei de la data rândului.
    """

    _name = "construction.site.cash.report"
    _inherit = "construction.site.state.mixin"
    _description = "Construction Site Cash"
    _auto = False
    _order = "date"
    _depends = {
        "project.project": ["partner_id", "user_id", "company_id", "currency_id",
                            "account_id", "is_construction_site", "active"],
        "project.cashflow.budget.line": ["project_id", "date", "amount", "type", "category"],
        "project.task": ["project_id", "company_id", "is_construction_site"],
        "account.move": ["state", "move_type", "amount_total_signed"],
        "account.move.line": ["balance", "task_id", "account_id", "move_id"],
        "account.partial.reconcile": ["amount", "max_date", "debit_move_id", "credit_move_id"],
        "account.analytic.line": ["account_id", "amount", "date", "move_line_id"],
    }

    date = fields.Date(string="Data", readonly=True)
    project_id = fields.Many2one("project.project", string="Șantier", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Client", readonly=True)
    user_id = fields.Many2one("res.users", string="Manager proiect", readonly=True)
    company_id = fields.Many2one("res.company", string="Companie", readonly=True)
    currency_id = fields.Many2one("res.currency", string="Monedă", readonly=True)
    category = fields.Selection(selection="_selection_category", string="Categorie", readonly=True)

    planned_in = fields.Monetary(string="Încasări planificate", readonly=True)
    invoiced_in = fields.Monetary(string="Facturat", readonly=True)
    paid_in = fields.Monetary(string="Încasat", readonly=True)
    planned_out = fields.Monetary(string="Cost planificat", readonly=True)
    actual_out = fields.Monetary(string="Cost realizat", readonly=True)

    def _selection_category(self):
        budget_line = self.env["project.cashflow.budget.line"]
        return budget_line._fields["category"]._description_selection(self.env)

    def _rate_sql(self, currency, date):
        """Factorul monedă proiect -> monedă companie la `date` (1 dacă sunt egale)."""
        rate = ("(SELECT r.rate FROM res_currency_rate r"
                " WHERE r.currency_id = {cur} AND r.name <= {date}"
                " AND (r.company_id = c.id OR r.company_id IS NULL)"
                " ORDER BY r.company_id NULLS LAST, r.name DESC LIMIT 1)")
        return (f"(CASE WHEN {currency} = c.currency_id OR {currency} IS NULL THEN 1.0"
                f" ELSE COALESCE({rate.format(cur='c.currency_id', date=date)}, 1.0)"
                f" / COALESCE({rate.format(cur=currency, date=date)}, 1.0) END)")

    def _project_select(self):
        return f"""
                p.id AS project_id, p.partner_id, p.user_id,
                c.id AS company_id, c.currency_id AS currency_id,
                {self._site_state_sql()} AS site_state"""

    def _project_join(self, document_company=None):
        """Compania rândului: a documentului, apoi a proiectului, apoi compania curentă
        (proiectele fără companie sunt partajate între companii)."""
        companies = ", ".join(filter(None, (document_company, "p.company_id", str(self.env.company.id))))
        return f"""
            JOIN res_company c ON c.id = COALESCE({companies})"""

    def _budget_query(self):
        return f"""
            SELECT bl.date, {self._project_select()}, bl.category,
                   CASE WHEN bl.type = 'income' THEN bl.amount ELSE 0.0 END
                       * {self._rate_sql('p.currency_id', 'bl.date')} AS planned_in,
                   0.0 AS invoiced_in, 0.0 AS paid_in,
                   CASE WHEN bl.type = 'expense' THEN -bl.amount ELSE 0.0 END
                       * {self._rate_sql('p.currency_id', 'bl.date')} AS planned_out,
                   0.0 AS actual_out
            FROM project_cashflow_budget_line bl
            JOIN project_project p ON p.id = bl.project_id
            {self._project_join()}
            {self._site_closing_join()}
            WHERE p.is_construction_site
        """

    def _invoice_lines(self):
        """Liniile de venit ale facturilor de client, pe proiect (moneda companiei)."""
        return """
            SELECT aml.move_id, t.project_id, MIN(t.company_id) AS company_id,
                   SUM(-aml.balance) AS amount
            FROM account_move_line aml
            JOIN account_move am ON am.id = aml.move_id
            JOIN account_account acc ON acc.id = aml.account_id
            JOIN project_task t ON t.id = aml.task_id
            WHERE am.state = 'posted'
              AND am.move_type IN ('out_invoice', 'out_refund')
              AND acc.account_type IN ('income', 'income_other')
            GROUP BY aml.move_id, t.project_id
        """

    def _invoiced_query(self):
        return f"""
            SELECT am.invoice_date AS date, {self._project_select()}, NULL AS category,
                   0.0 AS planned_in, il.amount AS invoiced_in, 0.0 AS paid_in,
                   0.0 AS planned_out, 0.0 AS actual_out
            FROM ({self._invoice_lines()}) il
            JOIN account_move am ON am.id = il.move_id
            JOIN project_project p ON p.id = il.project_id
            {self._project_join('am.company_id')}
            {self._site_closing_join()}
            WHERE p.is_construction_site
        """

    def _paid_query(self):
        return f"""
            SELECT apr.max_date AS date, {self._project_select()}, NULL AS category,
                   0.0 AS planned_in, 0.0 AS invoiced_in,
                   apr.amount * il.amount / NULLIF(am.amount_total_signed, 0) AS paid_in,
                   0.0 AS planned_out, 0.0 AS actual_out
            FROM ({self._invoice_lines()}) il
            JOIN account_move am ON am.id = il.move_id AND am.move_type = 'out_invoice'
            JOIN account_move_line rec ON rec.move_id = am.id
            JOIN account_account racc ON racc.id = rec.account_id
                 AND racc.account_type = 'asset_receivable'
            JOIN account_partial_reconcile apr ON apr.debit_move_id = rec.id
            JOIN project_project p ON p.id = il.project_id
            {self._project_join('am.company_id')}
            {self._site_closing_join()}
            WHERE p.is_construction_site
        """

    def _actual_cost_query(self):
        cash_flow = self.env["project.cash.flow.report"]
        return f"""
            SELECT aal.date, {self._project_select()},
                   {cash_flow._invoiced_category_sql()} AS category,
                   0.0 AS planned_in, 0.0 AS invoiced_in, 0.0 AS paid_in,
                   0.0 AS planned_out, -aal.amount AS actual_out
            FROM account_analytic_line aal
            JOIN project_project p ON aal.account_id = p.account_id
            {cash_flow._join_invoiced()}
            {self._site_closing_join()}
            WHERE aal.amount < 0 AND p.is_construction_site
        """

    @property
    def _table_query(self):
        parts = " UNION ALL ".join(f"({q})" for q in (
            self._budget_query(), self._invoiced_query(),
            self._paid_query(), self._actual_cost_query(),
        ))
        return f"SELECT ROW_NUMBER() OVER () AS id, u.* FROM ({parts}) u"
