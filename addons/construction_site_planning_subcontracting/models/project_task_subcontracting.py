# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _


class TaskSubcontracting(models.Model):
    _inherit = "project.task.subcontracting"

    project_id = fields.Many2one(
        related="task_id.project_id", store=True, index=True
    )
    # Subcontracting lines are planned on the task horizon: the dates come
    # from the task (planned start date / deadline), not from the line.
    planned_date_start = fields.Datetime(
        string="Planned Start",
        compute="_compute_planned_dates",
        inverse="_inverse_planned_dates",
        store=True,
        help="Planned start date of the task the subcontracting belongs to.",
    )
    planned_date_end = fields.Datetime(
        string="Planned End",
        compute="_compute_planned_dates",
        inverse="_inverse_planned_dates",
        store=True,
        help="Deadline of the task the subcontracting belongs to.",
    )

    @api.depends("task_id.planned_date_begin", "task_id.date_deadline")
    def _compute_planned_dates(self):
        for line in self:
            line.planned_date_start = line.task_id.planned_date_begin
            line.planned_date_end = line.task_id.date_deadline

    def _inverse_planned_dates(self):
        # Moving a subcontracting pill in the Gantt reschedules the task
        # itself. Both dates are written in a single call so the
        # planned_date_begin <= date_deadline check constraint is evaluated
        # on the final values.
        for line in self:
            if not line.task_id:
                continue
            line.task_id.write({
                "planned_date_begin": line.planned_date_start,
                "date_deadline": line.planned_date_end,
            })

    @api.depends("product_id.name", "task_id.name")
    def _compute_display_name(self):
        for line in self:
            name = line.product_id.display_name or _("Subcontracting")
            if line.task_id:
                name = "%s · %s" % (name, line.task_id.name)
            line.display_name = name
