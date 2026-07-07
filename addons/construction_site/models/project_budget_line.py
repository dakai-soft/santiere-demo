from odoo import models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    task_product_id = fields.Many2one('project.task.product', copy=False, ondelete='cascade')