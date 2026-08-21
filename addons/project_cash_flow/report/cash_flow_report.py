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
                -bl.amount as planned,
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
    # Analytic lines carry no budget category and nothing links them back
    # to a budget line, so actuals are reported as uncategorized.
    # ------------------------------------------------------------------

    def _select_invoiced(self, flow_type, sign_operator, id_offset):
        return f"""
            SELECT
                aal.id * 10 + {id_offset} as id,
                aal.date as date,
                p.id as project_id,
                p.currency_id,
                0.0 as planned,
                aal.amount as invoiced,
                0.0 as paid,
                '{flow_type}' as flow_type,
                'other' as category
            FROM account_analytic_line aal
            JOIN project_project p ON aal.account_id = p.account_id
            WHERE aal.amount {sign_operator} 0
        """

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