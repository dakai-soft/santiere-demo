from odoo import models, fields, _

class SaleOrderConstructionName(models.TransientModel):

    _name = 'sale.order.construction.name'

    wiz_id = fields.Many2one('sale.order.construction.name')
    order_ids = fields.Many2many("sale.order")
    construction_order_id = fields.Many2one("sale.order")
    obiectiv = fields.Char("Construction project name")
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company.id)
    main_task_name = fields.Char(related="company_id.main_task_name", readonly=False)
    construction_order_ids = fields.One2many("sale.order.construction.name", "wiz_id")
    email = fields.Boolean()
    # PM-ul creează proiectul generat la confirmare, nu cine confirmă comanda.
    user_id = fields.Many2one("res.users", string="Project Manager", domain=[("share", "=", False)])

    def execute(self):
        # comanda -> PM; proiectul comenzii se creează în numele PM-ului
        managers = {}
        if self.construction_order_id:
            self.construction_order_id.obiectiv = self.obiectiv
            managers[self.construction_order_id.id] = self.user_id.id
        for construction_order_id in self.construction_order_ids:
            construction_order_id.construction_order_id.obiectiv = construction_order_id.obiectiv
            managers[construction_order_id.construction_order_id.id] = construction_order_id.user_id.id
        if self.email:
            return self.order_ids.action_quotation_send()
        return self.order_ids.with_context(construction_project_managers=managers).action_confirm()