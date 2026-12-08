# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ConstructionBookRule(models.Model):
    _inherit = "construction.book.rule"

    def _attachments(self, records):
        # documents rendered by Odoo before: the template goes now, with its keys
        return super()._attachments(records).filtered(lambda a: a.attachment_source != "processed")
