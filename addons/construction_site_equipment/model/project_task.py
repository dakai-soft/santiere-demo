# Copyright 2022 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _


class Task(models.Model):
    _inherit = "project.task"

    task_equipment_ids = fields.One2many(
        "project.task.equipment", "task_id", string="Equipment", copy=True,
    )
    equipment_planned_cost = fields.Monetary(
        compute="_compute_equipment_cost", string="Equipment Planned Cost", store=True
    )
    equipment_cost = fields.Monetary(
        compute="_compute_equipment_cost", string="Equipment Cost", store=True
    )
    equipment_planned_cost_company = fields.Monetary(
        compute="_compute_equipment_cost", currency_field="company_currency_id", store=True
    )
    equipment_cost_company = fields.Monetary(
        compute="_compute_equipment_cost", currency_field="company_currency_id", store=True
    )
    equipment_ok = fields.Boolean("Equipment")

    def _convert_related_currency_lines(self):
        super()._convert_related_currency_lines()
        for equipment in self.task_equipment_ids:
            equipment.convert_all_prices()

    def _get_currency_preview_categories(self):
        categories = super()._get_currency_preview_categories()
        categories.append({
            'category': 'equipment',
            'label': _("Equipment"),
            'line_field': 'task_equipment_ids',
        })
        return categories

    def _compute_planned_cost_equipment(self):
        equipment_planned_cost = equipment_cost = 0
        equipment_planned_cost_company = equipment_cost_company = 0
        for equipment in self.task_equipment_ids:
            equipment_planned_cost += equipment.planned_cost
            equipment_cost += equipment.effective_cost
            equipment_planned_cost_company += equipment.planned_cost_company
            equipment_cost_company += equipment.effective_cost_company
        return (equipment_planned_cost, equipment_cost,
                equipment_planned_cost_company, equipment_cost_company)


    @api.depends("task_equipment_ids", "task_equipment_ids.planned_cost", "task_equipment_ids.effective_cost",
                 "task_equipment_ids.planned_cost_company", "task_equipment_ids.effective_cost_company")
    def _compute_equipment_cost(self):
        for task in self:
            (equipment_planned_cost, equipment_cost,
             equipment_planned_cost_company, equipment_cost_company) = task._compute_planned_cost_equipment()
            task.equipment_planned_cost = equipment_planned_cost
            task.equipment_cost = equipment_cost
            task.equipment_planned_cost_company = equipment_planned_cost_company
            task.equipment_cost_company = equipment_cost_company
            task._compute_total_cost()

    def _sumCost(self):
        cost = super(Task, self)._sumCost()
        cost += self.equipment_cost
        return cost

    def _sumPlannedCost(self):
        planned_cost = super(Task, self)._sumPlannedCost()
        planned_cost += self.equipment_planned_cost
        return planned_cost

    def _sumCost_company(self):
        return super(Task, self)._sumCost_company() + self.equipment_cost_company

    def _sumPlannedCost_company(self):
        return super(Task, self)._sumPlannedCost_company() + self.equipment_planned_cost_company

    def _sumSalePrices(self, dType=None):
        res = super(Task, self)._sumSalePrices(dType=dType)
        if dType=='planned':
            res += sum(self.task_equipment_ids.mapped('price_total_planned'))
        elif dType=='reported':
            res += sum(self.task_equipment_ids.mapped('price_total_received'))
        return res

    def action_open_reports_equipment(self):
        action = self.sudo().env.ref('construction_site_equipment.project_task_equipment_report_action').read()[0]
        action.update({'domain': [('project_id', '=', self.project_id.id), '|', ('parent_id', '=', self.project_id.id), ('task_id', '=', self.id)]})
        return action