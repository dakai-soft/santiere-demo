# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ProductCategoryReportMixin(models.AbstractModel):
    """Product category and parent category on a SQL report. The report selects them
    from its cost lines (``construction.site.product.category.snapshot``): the category the
    product had when it was set on the line, not the current one."""

    _name = "construction.site.product.category.mixin"
    _description = "Construction Site Report: Product Category"

    product_categ_id = fields.Many2one("product.category", string="Product Category", readonly=True)
    product_parent_categ_id = fields.Many2one(
        "product.category", string="Parent Product Category", readonly=True,
        help="Parent of the product category; the category itself when it has no parent.")


class ProjectTaskProductReport(models.Model):
    _name = "project.task.product.report"
    _inherit = ["project.task.product.report", "construction.site.product.category.mixin"]


class ProjectTaskMoveReport(models.Model):
    _name = "project.task.move.report"
    _inherit = ["project.task.move.report", "construction.site.product.category.mixin"]
