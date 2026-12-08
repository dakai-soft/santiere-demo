# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import api, fields, models


class ConstructionBookChecklist(models.Model):
    """A required document of a book: provided when an included document fulfils it."""

    _name = "construction.book.checklist"
    _description = "Construction Book Required Document Status"
    _order = "chapter_sequence, sequence, id"

    book_id = fields.Many2one("construction.book", required=True, index=True, ondelete="cascade")
    requirement_id = fields.Many2one("construction.book.requirement", required=True, ondelete="cascade")
    chapter_id = fields.Many2one(related="requirement_id.chapter_id")
    chapter_sequence = fields.Integer(related="requirement_id.chapter_sequence", store=True)
    sequence = fields.Integer(related="requirement_id.sequence", store=True)
    code = fields.Char(related="requirement_id.code")
    mandatory = fields.Boolean(related="requirement_id.mandatory")
    stage = fields.Selection(related="requirement_id.stage")
    responsible = fields.Char(related="requirement_id.responsible")
    line_ids = fields.One2many(compute="_compute_line_ids", comodel_name="construction.book.line", string="Documents")
    state = fields.Selection([("missing", "Missing"), ("provided", "Provided")], compute="_compute_state", store=True)

    _requirement_uniq = models.Constraint("unique(book_id, requirement_id)", "A required document appears once per book.")

    def _lines(self):
        self.ensure_one()
        return self.book_id.line_ids.filtered(lambda l: l.requirement_id == self.requirement_id and l.included)

    def _compute_line_ids(self):
        for item in self:
            item.line_ids = item._lines()

    @api.depends("book_id.line_ids.requirement_id", "book_id.line_ids.included")
    def _compute_state(self):
        for item in self:
            item.state = "provided" if item._lines() else "missing"
