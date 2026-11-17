from odoo import api, models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    equipment_id = fields.Many2one('project.task.equipment', copy=False, ondelete='cascade', index='btree_not_null')
    category = fields.Selection(selection_add=[('equipment', 'Equipment')], ondelete={'equipment': 'cascade'})

    def _resource_line(self):
        return self.equipment_id or super()._resource_line()

    @api.depends('equipment_id.planned_date')
    def _compute_date(self):
        return super()._compute_date()

    @api.depends('equipment_id.planned_cost')
    def _compute_amount(self):
        return super()._compute_amount()
