# -*- coding: utf-8 -*-
from odoo import models, fields, tools


class ProjectCashFlowReport(models.Model):
    _name = 'project.cash.flow.report'
    _description = 'Project Cash Flow Report (Daily)'
    _auto = False
    _order = 'date desc'

    id = fields.Id()
    date = fields.Date('Date', readonly=True)
    project_id = fields.Many2one('project.project', 'Project', readonly=True)
    currency_id = fields.Many2one('res.currency', 'Currency', readonly=True)
    planned = fields.Monetary('Planned', readonly=True, currency_field='currency_id')
    invoiced = fields.Monetary('Invoiced', readonly=True, currency_field='currency_id')
    paid = fields.Monetary('Paid', readonly=True, currency_field='currency_id')
    flow_type = fields.Selection([
        ('in', 'Income'),
        ('out', 'Expense')
    ], string='Flow Type')
    # Mirrors the budget line categories, so that values added through
    # selection_add by other modules show up here with their own label.
    category = fields.Selection(selection='_selection_category', string='Category', readonly=True)

    def _selection_category(self):
        budget_line = self.env['project.cashflow.budget.line']
        return budget_line._fields['category']._description_selection(self.env)

    # ------------------------------------------------------------------
    # Planned: the budget lines, on the date they are planned for
    # ------------------------------------------------------------------

    # INCOME - select
    def _select_in(self):
        return """
            SELECT
                bl.id * 10 + 1 as id,
                bl.date as date,
                bl.project_id,
                p.currency_id,
                bl.amount as planned,
                0.0 as invoiced,
                0.0 as paid,
                'in' as flow_type,
                bl.category
             FROM project_cashflow_budget_line bl
        """

    # INCOME - join
    def _join_in(self):
        return """
           JOIN project_project p ON bl.project_id = p.id
        """

    # INCOME - where
    def _where_in(self):
        return """
            WHERE bl.type = 'income'
        """

    # EXPENSE - select
    def _select_out(self):
        return """
            SELECT
                bl.id * 10 + 2 as id,
                bl.date,
                bl.project_id,
                p.currency_id,
                bl.amount as planned,
                0.0 as invoiced,
                0.0 as paid,
                'out' as flow_type,
                bl.category
            FROM project_cashflow_budget_line bl
        """

    # EXPENSE - join
    def _join_out(self):
        return """
           JOIN project_project p ON bl.project_id = p.id
        """

    # EXPENSE - where
    def _where_out(self):
        return """
            WHERE bl.type = 'expense'
        """

    # ------------------------------------------------------------------
    # Actuals: the analytic lines, on the date they actually happened.
    # Analytic lines carry no budget category: it is derived from the
    # document behind them, see `_invoiced_category_sql`.
    # ------------------------------------------------------------------

    def _select_invoiced(self, flow_type, sign_operator, id_offset):
        return f"""
            SELECT
                aal.id * 10 + {id_offset} as id,
                aal.date as date,
                p.id as project_id,
                p.currency_id,
                0.0 as planned,
                {self._invoiced_amount_sql()} as invoiced,
                {self._paid_amount_sql()} as paid,
                '{flow_type}' as flow_type,
                {self._invoiced_category_sql()} as category
            FROM account_analytic_line aal
            JOIN project_project p ON aal.account_id = p.account_id
            {self._join_invoiced()}
            WHERE aal.amount {sign_operator} 0
        """

    def _invoiced_category_sql(self):
        """Categoria liniei analitice, din documentul care a generat-o.

        Aici: pontajul (linie cu proiect și fără linie contabilă) e manoperă,
        restul `other`. Modulele care leagă linia de o resursă suprascriu
        metoda și întorc `CASE WHEN <legătura lor> THEN '<categorie>'
        ELSE super() END`; au la dispoziție `aal`, `aml` și `am`
        din `_join_invoiced`.
        """
        return """
            CASE
                WHEN aal.project_id IS NOT NULL AND aal.move_line_id IS NULL THEN 'labor'
                ELSE 'other'
            END
        """

    def _invoiced_amount_sql(self):
        """Suma liniei analitice în moneda proiectului.

        Aceeași regulă ca `project.project._analytic_amount_in_currency`,
        ține-le sincronizate:

        1. documentul e emis în moneda proiectului → suma exactă din document,
           cu cota analitică și semnul liniei: `amount * amount_currency / balance`;
        2. moneda companiei e moneda proiectului → `amount`;
        3. altfel, conversie din moneda companiei la cursul din data liniei.

        Cursurile stau în ramura 3: Postgres le caută doar pentru liniile
        care chiar se convertesc.
        """
        return f"""
            CASE
                WHEN aml.currency_id = p.currency_id AND aml.balance != 0
                    THEN aal.amount * aml.amount_currency / aml.balance
                WHEN aal.currency_id = p.currency_id
                    THEN aal.amount
                ELSE aal.amount * {self._rate_sql('p.currency_id')}
                                / {self._rate_sql('aal.currency_id')}
            END
        """

    def _paid_amount_sql(self):
        """Partea plătită din suma liniei, în moneda proiectului.

        Implicit 0: încasările și plățile nu se calculează aici. Modulele care
        le calculează (ex. `project_cost_report`) suprascriu metoda; au la
        dispoziție `aml` și `am` (documentul liniei) din `_join_invoiced`.
        """
        return "0.0"

    def _join_invoiced(self):
        return """
            LEFT JOIN account_move_line aml ON aml.id = aal.move_line_id
            LEFT JOIN account_move am ON am.id = aml.move_id
            JOIN res_company c ON c.id = aal.company_id
        """

    def _rate_sql(self, currency):
        """Cursul `currency` la data liniei analitice, ca `res.currency._get_rates`.

        Acolo: cursurile companiei rădăcină sau globale (fără companie),
        ordonate după `company_id` (NULL la final), apoi după dată. Echivalent:
        ultimul curs cu data <= data liniei al rădăcinii, altfel cel global;
        altfel cel mai vechi curs al rădăcinii, altfel cel global; altfel 1.0.

        Separate, căutările citesc o singură intrare din indexul
        `res.currency.rate` (currency_id, company_id, name). `company_id` stă
        în ORDER BY pentru `IS NULL`: altfel Postgres sortează toate cursurile
        globale ale monedei în loc să parcurgă indexul în ordine.
        """
        root = "r.company_id = SPLIT_PART(c.parent_path, '/', 1)::int"
        lookups = (
            f"""(SELECT r.rate FROM res_currency_rate r
                 WHERE r.currency_id = {currency} AND {company} {date}
                 ORDER BY r.company_id {order}, r.name {order} LIMIT 1)"""
            for date, order in (("AND r.name <= aal.date", "DESC"), ("", "ASC"))
            for company in (root, "r.company_id IS NULL")
        )
        return f"COALESCE({', '.join(lookups)}, 1.0)"

    # ------------------------------------------------------------------

    def _query_parts(self):
        return [
            self._select_in() + self._join_in() + self._where_in(),
            self._select_out() + self._join_out() + self._where_out(),
            self._select_invoiced('in', '>', 3),
            self._select_invoiced('out', '<', 4),
        ]

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        query = " UNION ALL ".join(self._query_parts())
        self.env.cr.execute(f"""
            CREATE OR REPLACE VIEW {self._table} AS ({query})
        """)