from odoo import models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    transport_id = fields.Many2one('project.task.transport', copy=False,ondelete='cascade')
    category = fields.Selection(selection_add=[('transport', 'Transport')], ondelete={'transport': 'cascade'})