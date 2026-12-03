# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import api, fields, models


def snapshot_product_category(cr, table):
    """Migration helper: the cost lines of ``table`` keep the category their product has
    now. Filled in SQL before the ORM creates the columns, so a large table is not
    recomputed record by record."""
    cr.execute(f"""
        ALTER TABLE {table}
            ADD COLUMN IF NOT EXISTS product_categ_id integer,
            ADD COLUMN IF NOT EXISTS product_parent_categ_id integer
    """)
    cr.execute(f"""
        UPDATE {table} line
           SET product_categ_id = tmpl.categ_id,
               product_parent_categ_id = COALESCE(categ.parent_id, categ.id)
          FROM product_product product
          JOIN product_template tmpl ON tmpl.id = product.product_tmpl_id
          LEFT JOIN product_category categ ON categ.id = tmpl.categ_id
         WHERE product.id = line.product_id
    """)


class ProductCategorySnapshot(models.AbstractModel):
    """Category of the product of a cost line, kept as it was when the product was set:
    moving the product to another category later does not change the history of the
    reports."""

    _name = "construction.site.product.category.snapshot"
    _description = "Construction Site: Product Category of a Cost Line"

    product_categ_id = fields.Many2one(
        "product.category", string="Product Category", compute="_compute_product_categ",
        store=True, index="btree_not_null",
        help="Category of the product when it was set on the line; a later change of the "
             "product category does not change it.")
    product_parent_categ_id = fields.Many2one(
        "product.category", string="Parent Product Category", compute="_compute_product_categ",
        store=True, help="Parent of the product category (the category itself when it has no parent).")

    @api.depends("product_id")
    def _compute_product_categ(self):
        # only the product: the category of the product is read when it is set, not followed
        for line in self:
            categ = line.product_id.categ_id
            line.product_categ_id = categ
            line.product_parent_categ_id = categ.parent_id or categ


class ProjectTaskProduct(models.Model):
    _name = "project.task.product"
    _inherit = ["project.task.product", "construction.site.product.category.snapshot"]


class AccountMoveLine(models.Model):
    _name = "account.move.line"
    _inherit = ["account.move.line", "construction.site.product.category.snapshot"]
