from odoo import models, fields, api

class Project(models.Model):
    _inherit = 'project.project'

    cashflow_report_ids = fields.One2many(
        'project.cash.flow.report',
        'project_id',
        string='Linii Cash Flow'
    )
    
    budget_line_ids = fields.One2many(
        'project.cashflow.budget.line',
        'project_id',
        string='Linii Buget Planificat'
    )
    
    currency_id = fields.Many2one('res.currency', compute="_compute_currency_id", string="Currency", readonly=True, export_string_translation=False, store=True)

    invoiced_revenue = fields.Float(string="Invoiced Revenue", currency_field='currency_id',)
    
    invoiced_expense = fields.Float(string="Invoiced Expense", currency_field='currency_id',)

    total_planned_revenue = fields.Monetary(compute='_compute_cashflow_totals')
    total_planned_expense = fields.Monetary(compute='_compute_cashflow_totals')
    
    cash_flow_display = fields.Boolean()

    def _compute_cashflow_totals(self):
        for project in self:
            data = self.env['project.cash.flow.report'].read_group(
                [('project_id', '=', project.id)],
                ['planned', 'flow_type'],
                ['flow_type']
            )
            project.total_planned_revenue = sum(d['planned'] for d in data if d['flow_type'] == 'in')
            project.total_planned_expense = abs(sum(d['planned'] for d in data if d['flow_type'] == 'out'))

    def action_view_cashflow(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Cash Flow Project',
            'res_model': 'project.cash.flow.report',
            'view_mode': 'pivot,graph,list',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }
            
    def _get_analytic_lines(self, project):
        if not project.account_id:
            return self.env['account.analytic.line']

        analytic_id = str(project.account_id.id)

        all_lines = self.env['account.analytic.line'].search([])
        return all_lines.filtered(
            lambda l: analytic_id in (l.analytic_distribution or {})
        )
        
    def compute_invoiced_revenue(self, projects):
        for project in projects:
            if not project.account_id:
                project.invoiced_revenue = 0.0
                continue

            analytic_id = str(project.account_id.id)
            project_currency = project.currency_id
            lines = self._get_analytic_lines(project).filtered(lambda l: l.amount > 0)

            project.invoiced_revenue = sum(
                project._get_distributed_amount(l, analytic_id, project_currency)
                for l in lines
            )

    def compute_invoiced_expense(self, projects):
        for project in projects:
            if not project.account_id:
                project.invoiced_expense = 0.0
                continue

            analytic_id = str(project.account_id.id)
            project_currency = project.currency_id
            lines = self._get_analytic_lines(project).filtered(lambda l: l.amount < 0)

            project.invoiced_expense = sum(
                project._get_distributed_amount(l, analytic_id, project_currency)
                for l in lines
            )
        
    def _get_distributed_amount(self, line, analytic_id, project_currency):
        company = self.company_id or self.env.company
        amount = line.currency_id._convert(line.amount, project_currency, company, line.date)

        if not line.analytic_distribution:
            return amount

        percentage = line.analytic_distribution.get(analytic_id, 0)
        if not percentage:
            return 0.0

        return amount * percentage / 100
    
    def action_refresh_invoiced_amounts(self):
        self.compute_invoiced_revenue(self)
        self.compute_invoiced_expense(self)

    def _cron_refresh_invoiced_amounts(self):
        projects = self.env['project.project'].search([])
        self.compute_invoiced_revenue(projects)
        self.compute_invoiced_expense(projects)