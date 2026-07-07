from odoo import models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    equipment_id = fields.Many2one('project.task.equipment', copy=False,ondelete='cascade')
    category = fields.Selection(selection_add=[('equipment', 'Equipment')], ondelete={'equipment': 'cascade'})