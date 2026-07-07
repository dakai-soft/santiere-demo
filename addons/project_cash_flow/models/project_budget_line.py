from odoo import models, fields

class ProjectCashflowBudgetLine(models.Model):
    _name = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    name = fields.Char('Descriere', required=True)
    task_id = fields.Many2one('project.task', ondelete='cascade')
    project_id = fields.Many2one('project.project')
    date = fields.Date('Data Planificată', required=True, index=True)
    category = fields.Selection([
        ('labor', 'Forță de muncă'),
        ('material', 'Materiale'),
        ('subcon', 'Subcontractori'),
        ('other', 'Altele')
    ], string='Categorie', required=True, default='material')
    amount = fields.Monetary('Sumă Planificată')
    currency_id = fields.Many2one('res.currency', related='project_id.currency_id')
    type = fields.Selection([
        ('expense', 'Cheltuiala'),
        ('income', 'Venit'),
    ])