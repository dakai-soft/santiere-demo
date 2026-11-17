from odoo import api, fields, models


class TaskEquipment(models.Model):
    _inherit = "project.task.equipment"

    procurement_line_id = fields.Many2one('project.site.procurement.product', ondelete="cascade")

    @api.depends("equipment_id", "equipment_id.cost", "unit_cost_override",
                 "procurement_line_id", "procurement_line_id.e_hourly_cost")
    def _compute_hour_cost(self):
        """Costul orar din planul importat are prioritate față de costul
        utilajului; prețul dat explicit (unit_cost_override) rămâne primul."""
        imported = self.filtered(
            lambda s: not s.unit_cost_override and s.procurement_line_id.e_hourly_cost
        )
        super(TaskEquipment, self - imported)._compute_hour_cost()
        for s in imported:
            cost = s.procurement_line_id.e_hourly_cost
            date = s.task_id.create_date
            s.hour_cost = s.convert_price(cost, s.equipment_id.currency_id, date)
            s.hour_cost_company = s.convert_company(cost, s.equipment_id.currency_id, date)
