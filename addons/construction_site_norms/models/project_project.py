# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import fields, models, _


class ProjectProject(models.Model):
    _inherit = "project.project"

    norm_ids = fields.One2many(
        "construction.product.norm",
        "project_id",
        string="Installation Norms",
        help="Project specific norms overriding the general norm catalog.",
    )
    applicable_norm_count = fields.Integer(
        compute="_compute_applicable_norm_count",
        string="Applicable Norms",
    )

    def _compute_applicable_norm_count(self):
        norm_model = self.env["construction.product.norm"]
        for project in self:
            if not project.id:
                project.applicable_norm_count = 0
                continue
            project.applicable_norm_count = len(
                norm_model._get_applicable_norms(project)
            )

    def action_view_applicable_norms(self):
        """Smart button: the norms effectively applicable on this project
        (its own catalog + the general norms it does not override)."""
        self.ensure_one()
        norms = self.env["construction.product.norm"]._get_applicable_norms(self)
        return {
            "type": "ir.actions.act_window",
            "name": _("Applicable Norms"),
            "res_model": "construction.product.norm",
            "view_mode": "list,form",
            "domain": [("id", "in", norms.ids)],
            "views": [
                (self.env.ref(
                    "construction_site_norms."
                    "construction_product_norm_view_list_applicable"
                ).id, "list"),
                (False, "form"),
            ],
            "context": {"create": False},
        }
