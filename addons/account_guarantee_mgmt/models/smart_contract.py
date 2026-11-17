from odoo import models
from markupsafe import Markup

class SmartContract(models.Model):
    _inherit='smart.contract'
    
    def set_signed(self):
        self.ensure_one()

        if any(name == 'garantie' for name in self.related_data_ids.mapped('name')):
            guarantee = self.env['account.guarantee'].create({
                'partner_id': self.partner_id.id,
                'contract_id': self.id,
                'selected_data_id': self.related_data_ids.filtered(lambda r: r.name == 'garantie')[:1].id
            })
        
            self.message_post(
                body=Markup(f'Garantie: {guarantee._get_html_link()}')
            )

        return super().set_signed()