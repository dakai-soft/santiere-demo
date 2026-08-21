# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models


class ProjectTaskProduct(models.Model):
    _inherit = "project.task.product"

    norm_time_unit = fields.Float(
        string="Norm (min/unit)",
        compute="_compute_norm_time_unit",
        store=True,
        help="Installation time norm in minutes per unit, resolved from "
             "the project norms or from the general norm catalog.",
    )
    normed_hours = fields.Float(
        string="Normed Hours",
        compute="_compute_normed_hours",
        store=True,
        help="Planned quantity x installation norm: the planned "
             "normed time.",
    )
    effective_normed_hours = fields.Float(
        string="Normed Hours Done",
        compute="_compute_effective_normed_hours",
        store=True,
        help="Consumed quantity x installation norm: the realized "
             "normed time.",
    )

    @api.depends("product_id", "task_id.project_id")
    def _compute_norm_time_unit(self):
        norm_model = self.env["construction.product.norm"]
        lines_by_project = {}
        for line in self:
            project = line.task_id.project_id
            lines_by_project.setdefault(project, self.browse())
            lines_by_project[project] |= line
        for project, lines in lines_by_project.items():
            times = norm_model.get_norm_times(lines.mapped("product_id"), project)
            for line in lines:
                line.norm_time_unit = times.get(line.product_id.id, 0.0)

    @api.depends("planned_qty", "norm_time_unit")
    def _compute_normed_hours(self):
        for line in self:
            line.normed_hours = round(
                line.planned_qty * line.norm_time_unit / 60.0, 2
            )

    @api.depends("consumed_qty", "norm_time_unit")
    def _compute_effective_normed_hours(self):
        for line in self:
            line.effective_normed_hours = round(
                line.consumed_qty * line.norm_time_unit / 60.0, 2
            )
