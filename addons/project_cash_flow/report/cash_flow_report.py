# -*- coding: utf-8 -*-
from odoo import models, fields, tools

class ProjectCashFlowReport(models.Model):
    _name = 'project.cash.flow.report'
    _description = 'Raport Cash Flow Proiect (Zilnic)'
    _auto = False
    _order = 'date desc'

    id = fields.Id()
    date = fields.Date('Dată', readonly=True)
    project_id = fields.Many2one('project.project', 'Proiect', readonly=True)
    currency_id = fields.Many2one('res.currency', 'Monedă', readonly=True)
    planned = fields.Monetary('Planificat', readonly=True, currency_field='currency_id')
    invoiced = fields.Monetary('Facturat (Realizat)', readonly=True, currency_field='currency_id')
    paid = fields.Monetary('Plătit', readonly=True, currency_field='currency_id')
    flow_type = fields.Selection([
        ('in', 'Încasare'),
        ('out', 'Cheltuială')
    ], string='Tip Flux')
    category = fields.Selection([
        ('labor', 'Forță de muncă'),
        ('material', 'Materiale'),
        ('subcon', 'Subcontractori'),
        ('other', 'Altele')
    ], string='Categorie', readonly=True)
    
   # VENITURI - select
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
        
    # VENITURI - join
    def _join_in(self):
        return """
           JOIN project_project p ON bl.project_id = p.id
        """
        
    # VENITURI - where
    def _where_in(self):
        return """
            WHERE bl.type = 'income'
        """
        
    # CHELTUIELI - select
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
        
    # CHELTUIELI - join
    def _join_out(self):
        return """
           JOIN project_project p ON bl.project_id = p.id
        """
        
    # CHELTUIELI - where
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