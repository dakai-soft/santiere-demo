from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_amount
import logging

class Task(models.Model):
    _inherit = "project.task"

    planned_revenue = fields.Monetary(string="Task Subtotal Value", store=True, readonly=False, compute='_compute_distribute_revenu')

    @api.depends('parent_id.child_ids', 'parent_id.revenue', 'cost', 'planned_cost', 'account_move_line_ids','account_move_line_ids.move_id.state','sale_line_id.price_subtotal')
    def _compute_distribute_revenu(self):
        for s in self:
            cost_factor = s.__cost_factor()
            planned_cost_factor = s.__cost_factor(planned=True)
            # cost_factor is a ratio (currency-agnostic) so it applies to the
            # company-currency revenue as well.
            s.revenue_company = cost_factor and s.__getRealRevenuCompany() * cost_factor or 0
            s.planned_revenue_company = planned_cost_factor and s.__getPlannedRevenuCompany() * planned_cost_factor or 0

            if s.sale_line_id and not s.env.context.get('allow_currency_update'):
                task_currency = s.currency_id
                so_currency = s.sale_line_id.currency_id
                so_max_allowed = s.sale_line_id.price_subtotal or 0
                
                conversion_date = s.sale_line_id.order_id.date_order or fields.Date.today()
                
                max_allowed_in_task_currency = so_currency._convert(
                    so_max_allowed,
                    task_currency,
                    s.company_id,
                    conversion_date
                )
                
                if s.planned_revenue > max_allowed_in_task_currency:
                    planned_formatted = format_amount(s.env, s.planned_revenue, task_currency)
                    so_formatted = (
                        f"{format_amount(s.env, so_max_allowed, so_currency)} "
                        f"= {format_amount(s.env, max_allowed_in_task_currency, task_currency)}"
                    )
                    
                    raise ValidationError(_(
                        "The planned revenue (%s) cannot be bigger than the price on the sale order line (%s)."
                    ) % (planned_formatted, so_formatted))

    def action_reset_planned_revenue(self):
        for s in self:
            planned_cost_factor = s.__cost_factor(planned=True)
            s.planned_revenue = planned_cost_factor and s.__getPlannedRevenu() * planned_cost_factor or 0

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for r, vals in zip(records, vals_list):
            if 'planned_revenue' not in vals:
                planned_cost_factor = r.__cost_factor(planned=True)
                r.planned_revenue =  planned_cost_factor and r.__getPlannedRevenu() * planned_cost_factor or 0

        return records