from odoo import models, fields, api
import logging

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    guarantee_id = fields.Many2one(
        'account.guarantee',
        string="Garanție",
        index=True,
        compute="_compute_guarantee_id",
        store=True,
        readonly=False,
    )

    guarantee_value = fields.Char(compute="_compute_guarantee_value", store=True)

    @api.depends('guarantee_id')
    def _compute_guarantee_value(self):
        for record in self:
            related_data = record.guarantee_id.selected_data_id
            record.guarantee_value = related_data.text if related_data else False

    @api.depends('account_id', 'move_id.partner_id')
    def _compute_guarantee_id(self):
        for record in self:
            partner = record.move_id.partner_id
            if not partner or not record.account_id:
                record.guarantee_id = False
                continue
            # Legăm linia de garanția al cărei cont (din tip) corespunde contului liniei,
            # nu pur și simplu de prima garanție a partenerului.
            record.guarantee_id = self.env['account.guarantee'].search([
                ('partner_id', '=', partner.id),
                ('type_id.default_account_id', '=', record.account_id.id),
                ('state', 'in', ('draft', 'active')),
            ], limit=1)
