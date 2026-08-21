import base64
from odoo import fields, models, _
from .utils import *

class Purchase(models.Model):
    _inherit = "purchase.order"

    contract_id = fields.Many2one("smart.contract", string="Contract")
    
    def copy_data(self, default=None):
        vals_list = super().copy_data(default)
        
        for vals in vals_list:
            if vals.get('contract_id'):
                vals['contract_id'] = False

        return vals_list
    
    def sm_action_create_contract(self):
        action_create_contract_util(self, 'purchase')
        
    def action_open_smart_contract(self):
        return action_open_smart_contract_util(self)
    
    def action_add_attachment(self):
        action_add_attachment_util(self)
        
    def action_send_contract_via_message_compose(self):
        return action_send_contract_via_message_compose_util(self)