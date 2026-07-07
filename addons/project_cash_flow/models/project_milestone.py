from odoo import models, api

class ProjectMilestone(models.Model):
    _inherit='project.milestone'
    
    @api.model_create_multi
    def create(self, vals_list):
        record = super().create(vals_list)
        
        self.env['project.cashflow.budget.line'].create({
            'name': record.name,
            'project_id': record.project_id.id,
            'date': record.deadline or record.sale_line_id.order_id.validity_date,
            'category': 'other',
            'amount': record.sale_line_id.price_subtotal,
            'type': 'income',
        })
        
        return record