from odoo import api, models, fields

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    transport_id = fields.Many2one('project.task.transport', copy=False, ondelete='cascade', index='btree_not_null')
    category = fields.Selection(selection_add=[('transport', 'Transport')], ondelete={'transport': 'cascade'})

    def _resource_line(self):
        return self.transport_id or super()._resource_line()

    @api.depends('transport_id.planned_date')
    def _compute_date(self):
        return super()._compute_date()

    @api.depends('transport_id.planned_cost')
    def _compute_amount(self):
        return super()._compute_amount()
