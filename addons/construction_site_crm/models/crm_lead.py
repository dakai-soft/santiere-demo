from odoo import models, fields

class CrmLead(models.Model):
    _inherit='crm.lead'
    
    size = fields.Char(string='Size')
    scope = fields.Many2one(
        'project.category',
        string='Scope',
    )