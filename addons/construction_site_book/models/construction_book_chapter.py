# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ConstructionBookChapter(models.Model):
    """A chapter of the construction book: groups and orders its documents."""

    _name = "construction.book.chapter"
    _description = "Construction Book Chapter"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    code = fields.Char(help="Short code shown in the table of contents (e.g. A, B, C, D).")
    sequence = fields.Integer(default=10)
    type_id = fields.Many2one("construction.book.type", string="Book Type", index=True,
                              help="Empty: a chapter of every type.")
    active = fields.Boolean(default=True)
