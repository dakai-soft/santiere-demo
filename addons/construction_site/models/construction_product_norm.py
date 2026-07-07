# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ConstructionProductNorm(models.Model):
    """Installation/execution time norms per product.

    A norm without a project is part of the general norm catalog. A norm
    with a project overrides the general one for that project only.
    Products without a norm simply carry no installation time.
    """

    _name = "construction.product.norm"
    _description = "Product Installation Time Norm"
    _order = "product_id, project_id"

    active = fields.Boolean(default=True)
    product_id = fields.Many2one(
        "product.product", string="Product", required=True, index=True
    )
    uom_id = fields.Many2one(related="product_id.uom_id", string="Unit of Measure")
    project_id = fields.Many2one(
        "project.project",
        string="Project",
        index=True,
        ondelete="cascade",
        domain=[("is_construction_site", "=", True)],
        help="Leave empty for a general norm. Set a project to override "
             "the general norm on that project only.",
    )
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company
    )
    time_unit = fields.Float(
        string="Minutes / Unit",
        required=True,
        help="Installation/execution time in minutes for one unit of the "
             "product (in its base unit of measure). "
             "E.g. mounting 1 valve = 10 minutes.",
    )
    remarks = fields.Text(string="Remarks")

    @api.constrains("product_id", "project_id", "company_id", "active")
    def _check_unique_norm(self):
        for norm in self.filtered("active"):
            domain = [
                ("id", "!=", norm.id),
                ("product_id", "=", norm.product_id.id),
                ("project_id", "=", norm.project_id.id),
                ("company_id", "=", norm.company_id.id),
            ]
            if self.search_count(domain):
                raise ValidationError(
                    _("There is already a norm for product '%(product)s'%(project)s.",
                      product=norm.product_id.display_name,
                      project=norm.project_id
                      and _(" on project '%s'") % norm.project_id.display_name
                      or _(" in the general catalog"))
                )

    @api.model
    def _get_norm_minutes(self, product, project=None):
        """Resolve the applicable norm: project override first, then the
        general catalog. Returns minutes per unit (0.0 = no norm)."""
        if not product:
            return 0.0
        company = (project and project.company_id) or self.env.company
        domain = [
            ("product_id", "=", product.id),
            ("company_id", "in", [False, company.id]),
        ]
        if project:
            norm = self.search(
                domain + [("project_id", "=", project.id)], limit=1
            )
            if norm:
                return norm.time_unit
        norm = self.search(domain + [("project_id", "=", False)], limit=1)
        return norm.time_unit

    def _recompute_task_product_lines(self, products=None):
        """Refresh the stored normed time on the material lines impacted
        by a change in the norm catalog."""
        products = products or self.mapped("product_id")
        if not products:
            return
        lines = self.env["project.task.product"].search(
            [("product_id", "in", products.ids)]
        )
        if lines:
            lines._compute_norm_time_unit()

    @api.model_create_multi
    def create(self, vals_list):
        norms = super().create(vals_list)
        norms._recompute_task_product_lines()
        return norms

    def write(self, vals):
        products_before = self.mapped("product_id")
        res = super().write(vals)
        self._recompute_task_product_lines(
            products_before | self.mapped("product_id")
        )
        return res

    def unlink(self):
        products = self.mapped("product_id")
        res = super().unlink()
        self._recompute_task_product_lines(products)
        return res


class ProjectProject(models.Model):
    _inherit = "project.project"

    norm_ids = fields.One2many(
        "construction.product.norm",
        "project_id",
        string="Installation Norms",
        help="Project specific norms overriding the general norm catalog.",
    )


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
        for line in self:
            line.norm_time_unit = norm_model._get_norm_minutes(
                line.product_id, line.task_id.project_id
            )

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
