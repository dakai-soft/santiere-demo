from odoo import models, fields, api

class AccountPayment(models.Model):
    _inherit = 'account.payment'

    is_guarantee_payment = fields.Boolean(string="Este Plată Garanție", default=False)
    guarantee_id = fields.Many2one(
        'account.guarantee',
        string="Garanție Asociată"
    )

    def action_post(self):
        res = super(AccountPayment, self).action_post()
        for payment in self:
            if payment.is_guarantee_payment and payment.guarantee_id:
                # Propagăm guarantee_id către liniile de jurnal create de plată
                payment.move_id.line_ids.write({'guarantee_id': payment.guarantee_id.id})
        return res