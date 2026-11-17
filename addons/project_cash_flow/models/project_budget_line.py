from odoo import models, fields

class ProjectCashflowBudgetLine(models.Model):
    _name = 'project.cashflow.budget.line'
    _description = 'Detailed Budget Lines'

    name = fields.Char('Description', required=True)
    task_id = fields.Many2one('project.task', ondelete='cascade')
    project_id = fields.Many2one('project.project')
    milestone_id = fields.Many2one('project.milestone')
    date = fields.Date('Planned Date', required=True, index=True)
    # 'equipment' nu exista upstream, dar project_fitout_budget si
    # project_cost_structure il folosesc ca cheie de tip cost
    # (TIPCOST_KEYS, planned_equipment, budget.control.line). Scos de aici,
    # bucket-ul ramane gol in tacere.
    category = fields.Selection([
        ('labor', 'Labor'),
        ('material', 'Materials'),
        ('equipment', 'Equipment'),
        ('subcon', 'Subcontractors'),
        ('other', 'Other')
    ], string='Category', required=True, default='material')
    amount = fields.Monetary('Planned Amount')
    currency_id = fields.Many2one('res.currency', related='project_id.currency_id')
    type = fields.Selection([
        ('expense', 'Expense'),
        ('income', 'Income'),
    ])
