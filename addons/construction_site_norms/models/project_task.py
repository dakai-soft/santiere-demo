# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models


class ProjectTask(models.Model):
    _inherit = "project.task"

    material_normed_hours = fields.Float(
        string="Normed Hours (materials)",
        compute="_compute_material_normed_hours",
        store=True,
        help="Total planned installation time of the materials, "
             "according to the norms (planned qty x norm).",
    )
    material_effective_normed_hours = fields.Float(
        string="Normed Hours Done (materials)",
        compute="_compute_material_normed_hours",
        store=True,
        help="Total realized installation time of the materials, "
             "according to the norms (consumed qty x norm).",
    )

    @api.depends(
        "task_product_ids.normed_hours",
        "task_product_ids.effective_normed_hours",
    )
    def _compute_material_normed_hours(self):
        for task in self:
            task.material_normed_hours = sum(
                task.task_product_ids.mapped("normed_hours")
            )
            task.material_effective_normed_hours = sum(
                task.task_product_ids.mapped("effective_normed_hours")
            )
