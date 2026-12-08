# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ConstructionSiteClosingCheck(models.Model):
    _inherit = "construction.site.closing.check"

    section = fields.Selection(selection_add=[("documentation", "Documentation")],
                               ondelete={"documentation": "cascade"})
