# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    construction_book_output = fields.Boolean(
        string="Construction Book Output", copy=False,
        help="A generated book or table of contents: never a document of a book.")
    construction_book_key_template_id = fields.Many2one(
        "construction.book.key.template", string="Key Template", copy=False, index="btree_not_null",
        help="Document of a key template, attached to a task: filled with the keys of the task.")
    construction_book_origin_id = fields.Many2one(
        "ir.attachment", string="Template Document", copy=False,
        help="The document of the key template this one was copied from.")
