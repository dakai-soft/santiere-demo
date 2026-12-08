# -*- coding: utf-8 -*-
from odoo import models, fields, tools


class ProjectCashFlowReport(models.Model):
    _name = 'project.cash.flow.report'
    _description = 'Project Cash Flow Report (Daily)'
    _auto = False
    _order = 'date desc'

    # Un view SQL citește tabele, nu cache-ul ORM: `_depends` spune ce să se
    # scrie pe disc înaintea interogării (o linie de buget salvată în aceeași
    # tranzacție apare imediat în totaluri).
    _depends = {
        'project.cashflow.budget.line': [
            'name', 'date', 'project_id', 'task_id', 'milestone_id', 'category',
            'amount', 'type',
        ],
        'project.project': ['account_id', 'currency_id', 'company_id'],
        'account.analytic.line': [
            'name', 'date', 'amount', 'account_id', 'project_id', 'task_id',
            'partner_id', 'employee_id', 'move_line_id', 'currency_id', 'company_id',
        ],
        'account.move.line': [
            'move_id', 'account_id', 'currency_id', 'amount_currency', 'balance',
            'cashflow_category', 'date',
        ],
        'account.move': [
            'name', 'move_type', 'state', 'partner_id', 'amount_total',
            'amount_residual', 'amount_total_signed', 'origin_payment_id',
            'statement_line_id',
        ],
        'account.partial.reconcile': [
            'debit_move_id', 'credit_move_id', 'amount', 'max_date',
        ],
    }

    id = fields.Id()
    date = fields.Date('Date', readonly=True)
    project_id = fields.Many2one('project.project', 'Project', readonly=True)
    currency_id = fields.Many2one('res.currency', 'Currency', readonly=True)
    planned = fields.Monetary('Planned', readonly=True, currency_field='currency_id')
    invoiced = fields.Monetary('Invoiced', readonly=True, currency_field='currency_id')
    paid = fields.Monetary('Paid', readonly=True, currency_field='currency_id')
    # Măsuri pentru extensii (prognoză, sold de trezorerie): declarate aici, cu
    # 0.0 în toate părțile nucleului, ca o extensie să le umple fără să schimbe
    # numărul de coloane al UNION-ului.
    forecast = fields.Monetary('Forecast', readonly=True, currency_field='currency_id')
    cash = fields.Monetary('Cash', readonly=True, currency_field='currency_id')
    company_id = fields.Many2one('res.company', 'Company', readonly=True)
    flow_type = fields.Selection([
        ('in', 'Income'),
        ('out', 'Expense')
    ], string='Flow Type')
    # Mirrors the budget line categories, so that values added through
    # selection_add by other modules show up here with their own label.
    category = fields.Selection(selection='_selection_category', string='Category', readonly=True)

    # Documentul din care vine cifra: fiecare rând are exact unul — linia de
    # buget (planificat) sau linia analitică cu nota contabilă din spatele ei
    # (realizat; pontajele și liniile analitice manuale nu au notă). `document`
    # e numele lui, ca pivotul să poată grupa pe document.
    document_type = fields.Selection([
        ('budget_line', 'Budget Line'),
        ('milestone', 'Milestone'),
        ('customer_invoice', 'Customer Invoice'),
        ('customer_refund', 'Customer Credit Note'),
        ('vendor_bill', 'Vendor Bill'),
        ('vendor_refund', 'Vendor Refund'),
        ('journal_entry', 'Journal Entry'),
        ('payment', 'Payment'),
        ('timesheet', 'Timesheet'),
        ('analytic', 'Analytic Line'),
    ], string='Document Type', readonly=True)
    document = fields.Char('Document', readonly=True)
    partner_id = fields.Many2one('res.partner', 'Partner', readonly=True)
    task_id = fields.Many2one('project.task', 'Task', readonly=True)
    employee_id = fields.Many2one('hr.employee', 'Employee', readonly=True)
    move_id = fields.Many2one('account.move', 'Journal Entry', readonly=True)
    budget_line_id = fields.Many2one('project.cashflow.budget.line', 'Budget Line', readonly=True)
    milestone_id = fields.Many2one('project.milestone', 'Milestone', readonly=True)
    analytic_line_id = fields.Many2one('account.analytic.line', 'Analytic Line', readonly=True)

    def _selection_category(self):
        budget_line = self.env['project.cashflow.budget.line']
        return budget_line._fields['category']._description_selection(self.env)

    def action_open_document(self):
        """Deschide documentul din care vine cifra rândului."""
        self.ensure_one()
        document = self.move_id or self.budget_line_id or self.analytic_line_id
        return {
            'type': 'ir.actions.act_window',
            'name': self.document,
            'res_model': document._name,
            'res_id': document.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
        }

    # ------------------------------------------------------------------
    # Planned: the budget lines, on the date they are planned for
    # ------------------------------------------------------------------

    # Semnul vine din tipul liniei (`type`), nu din cum a fost tastată suma:
    # încasările +, plățile −, ca în tot raportul. Suma stă pozitivă pe linie.

    # INCOME - select
    def _select_in(self):
        return f"""
            SELECT
                bl.id * 10 + 1 as id,
                bl.date as date,
                bl.project_id,
                p.currency_id,
                ABS(bl.amount) as planned,
                0.0 as invoiced,
                0.0 as paid,
                0.0 as forecast,
                0.0 as cash,
                p.company_id,
                'in' as flow_type,
                bl.category,
                {self._planned_document_sql()}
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
        return f"""
            SELECT
                bl.id * 10 + 2 as id,
                bl.date,
                bl.project_id,
                p.currency_id,
                -ABS(bl.amount) as planned,
                0.0 as invoiced,
                0.0 as paid,
                0.0 as forecast,
                0.0 as cash,
                p.company_id,
                'out' as flow_type,
                bl.category,
                {self._planned_document_sql()}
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

    def _planned_document_sql(self):
        """Documentul rândului planificat: linia de buget, sau etapa ei."""
        return """
                CASE WHEN bl.milestone_id IS NOT NULL THEN 'milestone'
                     ELSE 'budget_line' END as document_type,
                bl.name as document,
                NULL::integer as partner_id,
                bl.task_id,
                NULL::integer as employee_id,
                NULL::integer as move_id,
                bl.id as budget_line_id,
                bl.milestone_id,
                NULL::integer as analytic_line_id
        """

    # ------------------------------------------------------------------
    # Actuals: the analytic lines, on the date they actually happened.
    # Analytic lines carry no budget category: it is derived from the
    # document behind them, see `_invoiced_category_sql`.
    # ------------------------------------------------------------------

    def _select_invoiced(self, flow_type, sign_operator=None, id_offset=3):
        """Realizatul unui sens (`flow_type`): liniile analitice ale proiectului.

        Sensul vine din document (`_flow_type_sql`), nu din semnul sumei: nota de
        credit către client e încasare negativă, nu plată. `sign_operator` a
        rămas în semnătură pentru extensiile vechi; nu mai e folosit.
        """
        return f"""
            SELECT
                aal.id * 10 + {id_offset} as id,
                aal.date as date,
                p.id as project_id,
                p.currency_id,
                0.0 as planned,
                {self._invoiced_amount_sql()} as invoiced,
                {self._paid_amount_sql()} as paid,
                0.0 as forecast,
                0.0 as cash,
                aal.company_id,
                '{flow_type}' as flow_type,
                {self._invoiced_category_sql()} as category,
                {self._invoiced_document_sql()}
            FROM account_analytic_line aal
            {self._join_project()}
            {self._join_invoiced()}
            WHERE aal.amount != 0 AND ({self._flow_type_sql()}) = '{flow_type}'
        """

    def _invoiced_document_sql(self):
        """Coloanele de document ale rândului de realizat (aceeași ordine ca
        `_planned_document_sql`). Extensiile care înlocuiesc realizatul le iau de
        aici, ca UNION-ul să aibă mereu aceleași coloane."""
        return f"""
                {self._document_type_sql()} as document_type,
                COALESCE(am.name, aal.name) as document,
                COALESCE(aal.partner_id, am.partner_id) as partner_id,
                aal.task_id,
                aal.employee_id,
                am.id as move_id,
                NULL::integer as budget_line_id,
                NULL::integer as milestone_id,
                aal.id as analytic_line_id
        """

    def _flow_type_sql(self):
        """Sensul liniei analitice, după document: tipul notei (client → 'in',
        furnizor → 'out'), apoi grupul contului (`internal_group`: venituri →
        'in', cheltuieli → 'out', inclusiv *Other Expenses*), abia apoi semnul.
        Au la dispoziție `aal`, `aml`, `am`, `aa`. Aceeași regulă ca
        `project.project._analytic_flow_type`, ține-le sincronizate."""
        return """
            CASE
                WHEN am.move_type IN ('out_invoice', 'out_refund', 'out_receipt') THEN 'in'
                WHEN am.move_type IN ('in_invoice', 'in_refund', 'in_receipt') THEN 'out'
                WHEN SPLIT_PART(aa.account_type, '_', 1) = 'income' THEN 'in'
                WHEN SPLIT_PART(aa.account_type, '_', 1) = 'expense' THEN 'out'
                WHEN aal.amount > 0 THEN 'in'
                ELSE 'out'
            END
        """

    def _project_attribution_sql(self, aal='aal'):
        """Proiectul liniei analitice: `project_id` al liniei (pontaje), altfel
        proiectul UNIC al contului analitic. Un cont comun mai multor proiecte
        (ex. `sale_project` din aceeași comandă) nu dublează linia: fără proiect
        pe linie, nu se atribuie niciunuia."""
        return f"""COALESCE({aal}.project_id, (
            SELECT MIN(pp.id) FROM project_project pp
             WHERE pp.account_id = {aal}.account_id
            HAVING COUNT(*) = 1))"""

    def _join_project(self):
        return f"JOIN project_project p ON p.id = {self._project_attribution_sql()}"

    def _invoiced_category_sql(self):
        """Categoria liniei analitice, din documentul care a generat-o.

        Linia de factură își poartă categoria (`account.move.line.cashflow_category`:
        documentul din spate, produsul sau contul, corectabilă de mână). Fără
        notă contabilă, pontajul (linie cu proiect) e manoperă, restul `other`.
        Au la dispoziție `aal`, `aml` și `am` din `_join_invoiced`.
        """
        return """
            CASE
                WHEN aml.cashflow_category IS NOT NULL THEN aml.cashflow_category
                WHEN aal.project_id IS NOT NULL AND aal.move_line_id IS NULL THEN 'labor'
                ELSE 'other'
            END
        """

    def _document_type_sql(self):
        """Tipul documentului din spatele liniei analitice."""
        return """
            CASE
                WHEN am.move_type IN ('out_invoice', 'out_receipt') THEN 'customer_invoice'
                WHEN am.move_type = 'out_refund' THEN 'customer_refund'
                WHEN am.move_type IN ('in_invoice', 'in_receipt') THEN 'vendor_bill'
                WHEN am.move_type = 'in_refund' THEN 'vendor_refund'
                WHEN am.id IS NOT NULL THEN 'journal_entry'
                WHEN aal.project_id IS NOT NULL THEN 'timesheet'
                ELSE 'analytic'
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

        Implicit 0: plătitul nu stă pe rândul facturii, ci pe rândurile de plată
        (`_select_paid_by_date`), datate cu plata. O extensie care pune aici o
        fracție ar dubla plătitul.
        """
        return "0.0"

    def _join_invoiced(self):
        return """
            LEFT JOIN account_move_line aml ON aml.id = aal.move_line_id
            LEFT JOIN account_move am ON am.id = aml.move_id
            LEFT JOIN account_account aa ON aa.id = aml.account_id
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

    # ------------------------------------------------------------------
    # Paid: one row per reconciliation, on the date of the payment
    # ------------------------------------------------------------------

    def _select_paid_by_date(self):
        """Plătitul la data plății: un rând pe reconcilierea facturii cu plata.

        Linia analitică a facturii primește partea din reconciliere
        (`partial.amount / |am.amount_total_signed|`, în moneda companiei),
        aplicată sumei ei în moneda proiectului. Data e cea a liniei de plată
        (contrapartida liniei de creanță/datorie a facturii). Sensul e al
        facturii. Id-urile: `partial.id * 10 + 5` nu e unic pe linie analitică,
        deci rândul folosește un id compus din linie și reconciliere.
        """
        return f"""
            SELECT
                (aal.id::bigint * 100000 + partial.id % 100000) * 10 + 5 as id,
                counter.date as date,
                p.id as project_id,
                p.currency_id,
                0.0 as planned,
                0.0 as invoiced,
                {self._invoiced_amount_sql()}
                    * partial.amount / NULLIF(ABS(am.amount_total_signed), 0) as paid,
                0.0 as forecast,
                0.0 as cash,
                aal.company_id,
                {self._flow_type_sql()} as flow_type,
                {self._invoiced_category_sql()} as category,
                'payment' as document_type,
                COALESCE(counter_move.name, am.name) as document,
                COALESCE(aal.partner_id, am.partner_id) as partner_id,
                aal.task_id,
                aal.employee_id,
                counter.move_id as move_id,
                NULL::integer as budget_line_id,
                NULL::integer as milestone_id,
                aal.id as analytic_line_id
            FROM account_analytic_line aal
            {self._join_project()}
            {self._join_invoiced()}
            JOIN account_move_line term ON term.move_id = am.id
                 AND term.display_type = 'payment_term'
            JOIN account_partial_reconcile partial
                 ON term.id IN (partial.debit_move_id, partial.credit_move_id)
            JOIN account_move_line counter ON counter.id =
                 CASE WHEN partial.debit_move_id = term.id
                      THEN partial.credit_move_id ELSE partial.debit_move_id END
            JOIN account_move counter_move ON counter_move.id = counter.move_id
            WHERE aal.amount != 0
              AND am.state = 'posted'
              AND {self._paid_counterpart_sql('counter_move')}
              AND am.move_type IN ('out_invoice', 'out_refund', 'in_invoice', 'in_refund')
        """

    def _paid_counterpart_sql(self, move):
        """Ce e bani: contrapartida reconcilierii e înregistrarea unei plăți
        (`origin_payment_id`) sau a unei linii de extras (`statement_line_id`).
        Compensările, notele de credit și diferențele de curs nu sunt încasări
        sau plăți; aceeași regulă ca `account.move._paid_by_payments_sql`."""
        return f"({move}.origin_payment_id IS NOT NULL OR {move}.statement_line_id IS NOT NULL)"

    def _query_parts(self):
        return [
            self._select_in() + self._join_in() + self._where_in(),
            self._select_out() + self._join_out() + self._where_out(),
            self._select_invoiced('in', id_offset=3),
            self._select_invoiced('out', id_offset=4),
            self._select_paid_by_date(),
        ]

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        query = " UNION ALL ".join(self._query_parts())
        self.env.cr.execute(f"""
            CREATE OR REPLACE VIEW {self._table} AS ({query})
        """)