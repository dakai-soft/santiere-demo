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
    norm_scope = fields.Selection(
        [
            ("general", "General Catalog"),
            ("project", "Project Catalog"),
        ],
        string="Scope",
        compute="_compute_norm_scope",
    )

    @api.depends("project_id")
    def _compute_norm_scope(self):
        for norm in self:
            norm.norm_scope = "project" if norm.project_id else "general"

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

    # ------------------------------------------------------------------
    # Resolution API (pricelist-like: the project catalog overrides the
    # general catalog, product by product)
    # ------------------------------------------------------------------
    @api.model
    def get_norm_time(self, product, project=None):
        """Return the normed time (minutes per unit) applicable to
        `product`, whatever the source: the norm of the `project` catalog
        if there is one, otherwise the general catalog, otherwise 0.0.

        This is the single entry point to read a norm, similar to how the
        sale price is resolved through the pricelists.
        """
        if not product:
            return 0.0
        return self.get_norm_times(product, project).get(product.id, 0.0)

    @api.model
    def get_norm_times(self, products, project=None):
        """Batch version of :meth:`get_norm_time`.

        Returns {product_id: minutes per unit} for every product in
        `products` (0.0 when no norm applies).
        """
        result = dict.fromkeys(products.ids, 0.0)
        if not products:
            return result
        company = (project and project.company_id) or self.env.company
        domain = [
            ("product_id", "in", products.ids),
            ("company_id", "in", [False, company.id]),
        ]
        for norm in self.search(domain + [("project_id", "=", False)]):
            result[norm.product_id.id] = norm.time_unit
        if project:
            # The project catalog REPLACES the general catalog.
            for norm in self.search(domain + [("project_id", "=", project.id)]):
                result[norm.product_id.id] = norm.time_unit
        return result

    @api.model
    def _get_norm_minutes(self, product, project=None):
        """Deprecated alias, kept for backward compatibility: use
        :meth:`get_norm_time` instead."""
        return self.get_norm_time(product, project)

    @api.model
    def _get_applicable_norms(self, project):
        """The norms effectively applicable on `project`: its own catalog
        plus the general norms it does not override."""
        company = project.company_id or self.env.company
        domain = [("company_id", "in", [False, company.id])]
        project_norms = self.search(domain + [("project_id", "=", project.id)])
        general_norms = self.search(domain + [
            ("project_id", "=", False),
            ("product_id", "not in", project_norms.product_id.ids),
        ])
        return project_norms | general_norms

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
                    "construction_site.construction_product_norm_view_list_applicable"
                ).id, "list"),
                (False, "form"),
            ],
            "context": {"create": False},
        }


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
