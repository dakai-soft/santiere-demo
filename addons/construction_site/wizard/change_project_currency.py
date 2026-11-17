from odoo import fields, models, _
from odoo.exceptions import UserError


class ChangeProjectCurrencyWizard(models.TransientModel):
    _name = "project.change.currency.wizard"
    _description = "Change Project Currency"

    project_id = fields.Many2one("project.project", required=True)
    current_currency_id = fields.Many2one(
        related="project_id.currency_id", string="Current Currency", readonly=True
    )
    new_currency_id = fields.Many2one("res.currency", string="New Currency", required=True)

    def action_confirm(self):
        self.ensure_one()
        if self.new_currency_id == self.project_id.currency_id:
            raise UserError(_("The new currency is the same as the current one."))
        self.project_id.update_currency(new_currency_id=self.new_currency_id.id)
