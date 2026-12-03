from odoo import fields, models, _

class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    purchase_force_qty = fields.Boolean(related="company_id.purchase_force_qty", readonly=False)
    procure_services = fields.Boolean(related="company_id.procure_services", readonly=False)
    main_task_create = fields.Boolean(related="company_id.main_task_create", readonly=False)
    main_task_name = fields.Char(related="company_id.main_task_name", readonly=False)
