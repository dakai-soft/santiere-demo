# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models


class ConstructionBookType(models.Model):
    """The kind of book a site keeps: its chapters, rules and required documents. A
    localization brings its own (e.g. the Romanian Cartea tehnică a construcției)."""

    _name = "construction.book.type"
    _description = "Construction Book Type"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    code = fields.Char()
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    country_id = fields.Many2one("res.country", help="The legislation the type follows; empty: any.")
    legal_basis = fields.Text(translate=True, help="The normative acts the book follows.")
    chapter_ids = fields.One2many("construction.book.chapter", "type_id", string="Chapters")
    requirement_ids = fields.One2many("construction.book.requirement", "type_id", string="Required Documents")


class ConstructionBookRequirement(models.Model):
    """A document the book must contain (a checklist item), with who provides it."""

    _name = "construction.book.requirement"
    _description = "Construction Book Required Document"
    _order = "chapter_sequence, sequence, id"

    type_id = fields.Many2one("construction.book.type", required=True, index=True, ondelete="cascade")
    chapter_id = fields.Many2one("construction.book.chapter", string="Chapter")
    chapter_sequence = fields.Integer(related="chapter_id.sequence", store=True)
    sequence = fields.Integer(default=10)
    code = fields.Char()
    name = fields.Char(required=True, translate=True)
    description = fields.Text(translate=True)
    mandatory = fields.Boolean(default=True)
    stage = fields.Selection(
        [("completion", "At Completion of the Works"), ("final", "At Final Reception"), ("operation", "During Operation")],
        default="completion", required=True,
        help="When the document must be in the book: the closing of the site asks for it at that stage.")
    responsible = fields.Char(translate=True, help="Who provides it (e.g. the designer, the contractor, the site supervisor).")
    active = fields.Boolean(default=True)
