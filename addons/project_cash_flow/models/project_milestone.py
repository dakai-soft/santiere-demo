from odoo import models, api, fields
import datetime

class ProjectMilestone(models.Model):
    _inherit='project.milestone'

    budget_line_ids = fields.One2many('project.cashflow.budget.line', 'milestone_id')
    invoice_dates = fields.Char(compute='_compute_invoice_dates')
    
    @api.model_create_multi
    def create(self, vals_list):
        record = super().create(vals_list)
        
        self.env['project.cashflow.budget.line'].create({
            'name': record.name,
            'milestone_id': record.id,
            'project_id': record.project_id.id,
            'date': record.deadline or record.sale_line_id.order_id.validity_date,
            'category': 'other',
            'amount': record.sale_line_id.price_subtotal,
            'type': 'income',
        })
        
        return record

    @api.depends('budget_line_ids', 'budget_line_ids.date')
    def _compute_invoice_dates(self):
        for milestone in self:
            milestone.invoice_dates = '\n'.join(
                line.date.strftime("%d/%m/%Y")
                for line in milestone.budget_line_ids if line.date
            )