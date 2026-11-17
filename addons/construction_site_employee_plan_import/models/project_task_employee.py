from odoo import api, fields, models


class TaskEmployees(models.Model):
    _inherit = "project.task.employee"

    procurement_line_id = fields.Many2one('project.site.procurement.product', ondelete="cascade")

    @api.depends("planned_hours", "hourly_cost", "hourly_cost_company",
                 "procurement_line_id", "procurement_line_id.hourly_cost")
    def _compute_planned_cost(self):
        """Costul orar din planul importat (în moneda task-ului) are prioritate
        față de costul orar al angajatului."""
        imported = self.filtered(lambda s: s.procurement_line_id.hourly_cost > 0)
        super(TaskEmployees, self - imported)._compute_planned_cost()
        for task_empl in imported:
            hcost = task_empl.procurement_line_id.hourly_cost
            hcost_company = task_empl.convert_company(
                hcost, task_empl.task_id.currency_id, task_empl.task_id.create_date
            )
            task_empl.planned_cost = -1 * task_empl.planned_hours * hcost
            task_empl.planned_cost_company = -1 * task_empl.planned_hours * hcost_company
