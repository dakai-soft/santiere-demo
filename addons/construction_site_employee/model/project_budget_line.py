from odoo import api, models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    employee_id = fields.Many2one('project.task.employee', copy=False, ondelete='cascade', index='btree_not_null')

    def _resource_line(self):
        return self.employee_id or super()._resource_line()

    @api.depends('employee_id.planned_date')
    def _compute_date(self):
        return super()._compute_date()

    @api.depends('employee_id.planned_cost')
    def _compute_amount(self):
        return super()._compute_amount()
