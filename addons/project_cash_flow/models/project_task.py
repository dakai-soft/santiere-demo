from odoo import models, fields, api
import logging

class ProjectTask(models.Model):
    _inherit = 'project.task'

    budget_line_ids = fields.One2many(
        'project.cashflow.budget.line',
        'task_id',
        string='Planned Budget Lines'
    )

    total_planned_cost = fields.Monetary(
        compute='_compute_total_planned_cost',
        string='Total Planned Cost',
        store=True
    )

    currency_id = fields.Many2one('res.currency', related='project_id.currency_id')
    cash_flow_display = fields.Boolean(related="project_id.cash_flow_display")

    @api.depends('budget_line_ids.amount', 'budget_line_ids.type')
    def _compute_total_planned_cost(self):
        for task in self:
            task.total_planned_cost = sum(task.budget_line_ids.filtered(lambda l: l.type == 'expense').mapped('amount'))
