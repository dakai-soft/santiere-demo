# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _


class TaskEquipment(models.Model):
    _name = "project.task.equipment"
    _inherit = ["project.task.equipment", "construction.planning.mixin"]

    project_id = fields.Many2one(
        related="task_id.project_id", store=True, index=True
    )

    @api.depends("planned_date", "planned_hours")
    def _compute_planned_dates(self):
        return super()._compute_planned_dates()

    @api.depends("equipment_id.name", "description", "task_id.name")
    def _compute_display_name(self):
        for line in self:
            name = line.equipment_id.name or line.description or _("Equipment")
            if line.task_id:
                name = "%s · %s" % (name, line.task_id.name)
            line.display_name = name
