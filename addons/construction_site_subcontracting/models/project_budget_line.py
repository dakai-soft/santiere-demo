from odoo import api, models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Detailed Budget Lines'

    subcontracting_id = fields.Many2one('project.task.subcontracting', copy=False, ondelete='cascade', index='btree_not_null')

    def _resource_line(self):
        return self.subcontracting_id or super()._resource_line()

    # data urmează sarcina (depinde deja de task_id), doar suma vine de aici
    @api.depends('subcontracting_id.planned_cost')
    def _compute_amount(self):
        return super()._compute_amount()
