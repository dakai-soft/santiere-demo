from odoo import models, fields, api


class CustomDecont(models.Model):
    _inherit = 'project.custom.decont'

    def action_validate(self):
        """ Extend the validation method to write to Analytic Lines """
        res = super().action_validate()
        AnalyticLine = self.env['account.analytic.line']

        for record in self:
            if record.project_id and record.project_id.analytic_account_id:
                AnalyticLine.create({
                    'name': f"Decont: {record.name}",
                    'account_id': record.project_id.analytic_account_id.id,
                    'date': record.date,  # Actual date
                    'amount': -record.total_amount,  # Expense
                    'project_id': record.project_id.id,
                    'unit_amount': 1,
                })
        return res
