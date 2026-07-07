from odoo import models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    employee_id = fields.Many2one('project.task.employee', copy=False,ondelete='cascade')