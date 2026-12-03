from odoo import fields, models


class SaleProjectConstruction(models.Model):
    _inherit = "sale.order"

    obiectiv = fields.Char("Objective", copy=False)
    
    def copy(self, default=None):
        default = dict(default or {})
        default['project_id'] = False
        default['contract_id'] = False
        return super().copy(default)
      

    def _prepare_analytic_account_data(self, prefix=None):
        res = super()._prepare_analytic_account_data(prefix=prefix)
        if self.obiectiv:
            res.update({
                'name': self.obiectiv,
                })
        return res

    def chackConstructionName(self, email=False):
        construction_order_ids = []
        for order in self:
            if order.order_line.mapped('product_id').filtered(lambda x: x.is_construction) and not order.obiectiv:
                construction_order_ids += [order.id]
        if construction_order_ids:
            ctx = self.env.context.copy()
            ctx.update({
                'default_order_ids': [(6,0,self.ids)],
                'default_email': email
            })
            if len(construction_order_ids) == 1:
                ctx.update({
                    'default_construction_order_id': construction_order_ids[0],
                })
            else:
                ctx.update({
                    'default_construction_order_ids': [(0, 0, {
                        'construction_order_id': co_id
                    }) for co_id in construction_order_ids],
                })
            return {
                "name": "Set Construction Project Name",
                "type": "ir.actions.act_window",
                "res_model": "sale.order.construction.name",
                "view_mode": "form",
                "target": "new",
                "context": ctx,
            }
        return False

    # def action_quotation_send(self):
    #     res = self.chackConstructionName(True)
    #     return res or super().action_quotation_send()

    def action_confirm(self):
        res = self.chackConstructionName()
        return res or super().action_confirm()

class SaleLineProjectObjective(models.Model):
    _inherit = "sale.order.line"

    def _action_launch_stock_rule(self, previous_product_uom_qty=False):
        self_non_construction_sale = self.filtered(lambda x: not x.order_id.obiectiv)
        return super(SaleLineProjectObjective, self_non_construction_sale)._action_launch_stock_rule(previous_product_uom_qty=previous_product_uom_qty)

    def _timesheet_service_generation(self):
        super(SaleLineProjectObjective, self)._timesheet_service_generation()
        for line in self:
            if line.product_id.is_storable and line.product_id.type == 'consu':
                project_id = self.mapped('project_id')
                section = self.filtered(lambda x: x.sequence < line.sequence and x.display_type == 'line_section').sorted(lambda x: x.sequence, reverse=True)
                task_name = section and section[0].name or 'Products Task'
                if project_id:
                    task = self.env['project.task'].search([('name', '=', task_name), ('project_id', '=', project_id.id)])
                    task_sum = task.planned_revenue
                    if not task:
                        task = self.env['project.task'].create({
                            'name': task_name,
                            'project_id': project_id.id,
                            'partner_id': line.order_id.partner_id.id,
                        })
                    task.task_product_ids = [(0, 0, {
                        'task_id': task.id,
                        'product_id': line.product_id.id,
                        'planned_qty': line.product_uom_qty,
                        'stock_move_ids': [(6, 0, line.move_ids.ids)],
                    })]
                    task.planned_revenue = task_sum + (line.price_unit * (1-line.discount/100) * line.product_uom_qty)

    def _timesheet_create_project_prepare_values(self):
        values = super()._timesheet_create_project_prepare_values()
        # PM-ul e cine creează proiectul, nu agentul de vânzări și nici PM-ul
        # șablonului. Un utilizator de portal (confirmare online) nu poate fi
        # PM: acolo rămâne valoarea standard.
        if not self.env.user.share:
            values['user_id'] = self.env.uid
        return values

    def _timesheet_create_project(self):
        # PM-ul ales în wizard creează proiectul: apare ca utilizator de creare
        # și, prin `_timesheet_create_project_prepare_values`, ca PM. `sudo()`
        # pentru că PM-ul nu are neapărat drepturi de vânzări.
        pm_id = self.env.context.get('construction_project_managers', {}).get(self.order_id.id)
        if not pm_id:
            return super()._timesheet_create_project()
        line = self.with_user(pm_id).sudo()
        return super(SaleLineProjectObjective, line)._timesheet_create_project().with_env(self.env)

    def _timesheet_create_task_prepare_values(self, project):
        # Descrierea liniei e calculată în limba clientului (`_compute_name`),
        # iar `sale_project` îi scoate prima linie doar dacă e egală cu
        # denumirea produsului în limba contextului. Comparația se face deci
        # tot în limba clientului; altfel, un utilizator cu altă limbă obține
        # sarcina numită după produs, nu după descriere.
        line = self.with_context(lang=self.order_id._get_lang())
        values = super(SaleLineProjectObjective, line)._timesheet_create_task_prepare_values(project)
        values['planned_revenue'] = self.price_subtotal
        return values