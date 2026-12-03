# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.addons.construction_site.models.product_category_snapshot import snapshot_product_category


def migrate(cr, version):
    """The subcontracting lines keep the category their product has now."""
    snapshot_product_category(cr, "project_task_subcontracting")
