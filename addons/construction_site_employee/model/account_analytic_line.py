from odoo import models, api

class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records:
            if not record.task_id or not record.employee_id:
                continue
            existing = self.env['project.task.employee'].search([
                ('task_id', '=', record.task_id.id),
                ('employee_id', '=', record.employee_id.id),
            ], limit=1)
            if not existing:
                self.env['project.task.employee'].create({
                    'task_id': record.task_id.id,
                    'employee_id': record.employee_id.id,
                    'effective_hours': record.unit_amount,
                })
        return records
        
    def unlink(self):
        if not self.env.context.get('skip_timesheet_sync'):
            for record in self:
                if not record.task_id or not record.employee_id:
                    continue
                other_timesheets = self.env['account.analytic.line'].search([
                    ('task_id', '=', record.task_id.id),
                    ('employee_id', '=', record.employee_id.id),
                    ('id', '!=', record.id),
                ], limit=1)
                if not other_timesheets:
                    self.env['project.task.employee'].search([
                        ('task_id', '=', record.task_id.id),
                        ('employee_id', '=', record.employee_id.id),
                    ]).with_context(skip_timesheet_sync=True).unlink()
        return super().unlink()