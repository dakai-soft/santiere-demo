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
