# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _

from .fleet_vehicle import DEFAULT_AVERAGE_SPEED


class TaskTransport(models.Model):
    _name = "project.task.transport"
    _inherit = ["project.task.transport", "construction.planning.mixin"]

    project_id = fields.Many2one(
        related="task_id.project_id", store=True, index=True
    )
    planned_hours = fields.Float(
        string="Planned Hours",
        compute="_compute_planned_hours",
        store=True,
        help="Planned kilometers divided by the vehicle average speed.",
    )

    def _planning_speed(self):
        self.ensure_one()
        speed = self.transport_id.average_speed
        return speed if speed > 0 else DEFAULT_AVERAGE_SPEED

    @api.depends("planned_kms", "transport_id.average_speed")
    def _compute_planned_hours(self):
        for line in self:
            line.planned_hours = round(line.planned_kms / line._planning_speed(), 2)

    @api.depends("planned_date", "planned_kms", "transport_id.average_speed")
    def _compute_planned_dates(self):
        return super()._compute_planned_dates()

    def _planning_set_hours(self, hours):
        # Resizing the pill reschedules the planned kilometers so the
        # duration keeps matching km / average speed.
        self.planned_kms = round(hours * self._planning_speed(), 2)

    @api.depends("transport_id.name", "description", "task_id.name")
    def _compute_display_name(self):
        for line in self:
            name = line.transport_id.name or line.description or _("Transport")
            if line.task_id:
                name = "%s · %s" % (name, line.task_id.name)
            line.display_name = name
