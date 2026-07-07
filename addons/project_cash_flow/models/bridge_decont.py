from odoo import models, fields, api


class CustomDecont(models.Model):
    _inherit = 'project.custom.decont'

    def action_validate(self):
        """ Extindem metoda de validare pentru a scrie în Analytic Lines """
        res = super().action_validate()
        AnalyticLine = self.env['account.analytic.line']

        for record in self:
            if record.project_id and record.project_id.analytic_account_id:
                AnalyticLine.create({
                    'name': f"Decont: {record.name}",
                    'account_id': record.project_id.analytic_account_id.id,
                    'date': record.date,  # Data realizării
                    'amount': -record.total_amount,  # Cheltuială
                    'project_id': record.project_id.id,
                    'unit_amount': 1,
                })
        return res