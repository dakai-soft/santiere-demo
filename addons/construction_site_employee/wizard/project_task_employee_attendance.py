from odoo import models, fields, api, Command

class ProjectTaskEmployeeAttendance(models.TransientModel):
    _name = "project.task.employee.attendance"
    _description = "Project Task Employee Attendance Wizard"

    task_id = fields.Many2one('project.task', string="Task")
    employee_id = fields.Many2one('hr.employee.public', string="Manager",
            domain=lambda self: [
            '&',
            ('id', 'child_of', self.env.user.employee_id.id),
            ('child_ids', '!=', False)
        ]
    )
    employee_ids = fields.Many2many('hr.employee.public', string="Employees")
    consumed_hours = fields.Integer(string="Time Consumed")
    date_attendance = fields.Date(string="Date", required=True, default=fields.Date.context_today)


    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        self.employee_ids = [Command.set(self.employee_id.ids + self.employee_id.child_ids.ids)]

    def action_confirm(self):
        for employee in self.employee_ids:
            self.env['account.analytic.line'].create({
                'project_id': self.task_id.project_id.id,
                'task_id': self.task_id.id,
                'employee_id': employee.id,
                'unit_amount': self.consumed_hours,
                'name': self.task_id.name,
                'date': self.date_attendance,
            })
            task_employee_id = self.task_id.task_employee_ids.filtered(lambda x: x.employee_id.id == employee.id)
            if task_employee_id:
                task_employee_id[0].effective_hours = self.consumed_hours
            else:
                self.task_id.task_employee_ids = [Command.create({
                    'employee_id': employee.id,
                    'effective_hours': self.consumed_hours
                })]