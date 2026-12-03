from odoo import api, fields, models

class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    # Linia din planificarea angajaților aleasă la crearea pontajului; nu se
    # recalculează, ca o planificare adăugată ulterior să nu mute pontajele.
    task_employee_id = fields.Many2one(
        'project.task.employee', string="Employee Planning",
        ondelete='set null', index='btree_not_null', copy=False,
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records:
            if not record.task_id or not record.employee_id:
                continue
            self._create_task_employee(record)
        return records

    def write(self, vals):
        if 'date' not in vals:
            return super().write(vals)

        old_dates = {rec.id: rec.date for rec in self}
        res = super().write(vals)

        for record in self:
            if not record.task_id or not record.employee_id:
                continue

            old_date = old_dates.get(record.id)
            new_date = vals['date']

            if old_date and old_date != new_date:
                self._create_task_employee(record)
                
        return res
        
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


    def _create_task_employee(self, record):
        TaskEmployee = self.env['project.task.employee']
        line = TaskEmployee._find_for_timesheet(record)
        if not line:
            line = TaskEmployee.create({
                'task_id': record.task_id.id,
                'employee_id': record.employee_id.id,
                'planned_date': record.date,
            })
        record.task_employee_id = line
