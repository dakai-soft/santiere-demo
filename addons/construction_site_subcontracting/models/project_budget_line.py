from odoo import models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    subcontracting_id = fields.Many2one('project.task.subcontracting', copy=False, ondelete='cascade')