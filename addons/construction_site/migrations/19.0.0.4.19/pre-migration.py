# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.addons.construction_site.models.product_category_snapshot import snapshot_product_category


def migrate(cr, version):
    """The material lines and the journal items keep the category their product has now."""
    for table in ("project_task_product", "account_move_line"):
        snapshot_product_category(cr, table)
