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
    category = fields.Selection([
        ('labor', 'Labor'),
        ('material', 'Materials'),
        ('subcon', 'Subcontractors'),
        ('other', 'Other')
    ], string='Category', readonly=True)

   # INCOME - select
    def _select_in(self):
        return """
            SELECT
                bl.id * 10 + 1 as id,
                bl.date as date,
                bl.project_id,
                p.currency_id,
                bl.amount as planned,
                p.invoiced_revenue as invoiced,
                0  as paid,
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
                p.invoiced_expense as invoiced,
                NULL as paid,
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

    def _query_parts(self):
        return [
            self._select_in() + self._join_in() + self._where_in(),
            self._select_out() + self._join_out() + self._where_out(),
        ]

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        query = " UNION ALL ".join(self._query_parts())
        self.env.cr.execute(f"""
            CREATE OR REPLACE VIEW {self._table} AS ({query})
        """)
