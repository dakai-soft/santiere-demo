# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import os

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

# a change of these fields changes the book: it has to be generated again
BOOK_FIELDS = {"sequence", "chapter_id", "included", "name", "code", "date", "attachment_id", "requirement_id"}


class ConstructionBookLine(models.Model):
    """A document of the construction book: one attachment, in one variant (any allowed type)."""

    _name = "construction.book.line"
    _description = "Construction Book Document"
    _order = "sequence, id"

    book_id = fields.Many2one("construction.book", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="book_id.company_id", store=True)
    sequence = fields.Integer(default=10)
    display_type = fields.Selection(
        [("line_section", "Chapter")], default=False,
        help="A chapter heading of the list: the documents under it are in its chapter.")
    chapter_id = fields.Many2one("construction.book.chapter", string="Chapter",
                                 domain="['|', ('type_id', '=', False), ('type_id', '=', book_type_id)]")
    book_type_id = fields.Many2one(related="book_id.type_id")
    requirement_id = fields.Many2one(
        "construction.book.requirement", string="Fulfils", domain="[('type_id', '=', book_type_id)]",
        help="The required document of the book this document provides.")
    chapter_sequence = fields.Integer(related="chapter_id.sequence", store=True)
    attachment_id = fields.Many2one("ir.attachment", string="File", ondelete="cascade")
    name = fields.Char(string="Title", compute="_compute_name", store=True, readonly=False, compute_sudo=True,
                       help="Title of the document in the table of contents.")
    code = fields.Char(string="Code")
    date = fields.Date(string="Date", compute="_compute_date", store=True, readonly=False, compute_sudo=True)
    task_id = fields.Many2one("project.task", string="Task")
    rule_id = fields.Many2one("construction.book.rule", string="Found By", ondelete="set null")
    included = fields.Boolean(string="In the Book", default=True)
    extension = fields.Char(compute="_compute_extension", compute_sudo=True)
    allowed = fields.Boolean(compute="_compute_extension", compute_sudo=True, help="The file type can go into the book.")
    # result of the last generation
    pages = fields.Integer(readonly=True, copy=False)
    page_from = fields.Integer(string="From Page", readonly=True, copy=False)
    page_to = fields.Integer(string="To Page", readonly=True, copy=False)
    conversion_state = fields.Selection(
        [("ok", "Included"), ("failed", "Not Included")], readonly=True, copy=False)
    conversion_error = fields.Char(readonly=True, copy=False)

    fill_missing = fields.Char(string="Missing Keys", readonly=True, copy=False,
                               help="Keys of the template without a value at the last generation.")

    _document_uniq = models.UniqueIndex(
        "(book_id, attachment_id, task_id) NULLS NOT DISTINCT WHERE display_type IS NULL",
        "A file appears once per task in a construction book.")
    _chapter_section_uniq = models.UniqueIndex(
        "(book_id, chapter_id) WHERE display_type IS NOT NULL", "A chapter appears once in a construction book.")
    _document_has_file = models.Constraint(
        "CHECK (display_type IS NOT NULL OR attachment_id IS NOT NULL)", "A document of the book needs a file.")

    @api.depends("attachment_id.name")
    def _compute_name(self):
        for line in self:
            if not line.name:
                line.name = os.path.splitext(line.attachment_id.name or "")[0]

    @api.depends("attachment_id.create_date")
    def _compute_date(self):
        for line in self:
            if not line.date and line.attachment_id.create_date:
                line.date = line.attachment_id.create_date.date()

    @api.model
    def _allowed_extension(self, filename, company):
        extension = os.path.splitext(filename or "")[1].lower().lstrip(".")
        company = company or self.env.company  # a site may have no company
        return bool(extension) and extension in company._construction_book_extensions()

    @api.depends("attachment_id.name", "book_id.company_id.construction_book_extensions")
    def _compute_extension(self):
        for line in self:
            line.extension = os.path.splitext(line.attachment_id.name or "")[1].lower().lstrip(".")
            line.allowed = self._allowed_extension(line.attachment_id.name, line.book_id.company_id)

    @api.constrains("included", "attachment_id")
    def _check_allowed(self):
        for line in self.sudo().filtered("included"):
            if not line.allowed:
                raise ValidationError(_("%(file)s cannot go into the construction book: the type %(ext)s "
                                        "is not allowed (Construction Site settings).",
                                        file=line.attachment_id.name, ext=line.extension or "-"))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.filtered(lambda line: not line.display_type).book_id._touch()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if BOOK_FIELDS & set(vals) and not self.env.context.get("construction_book_renumber"):
            self.book_id._touch()
        return res

    def unlink(self):
        books = self.book_id
        res = super().unlink()
        books.exists()._touch()
        return res

    def _fill_fields(self):
        """Values of the keys of the document when it is a template (``{key: value}``), filled
        by the conversion server; ``None``: the file goes as it is. A document of a key template
        gets every key of its task, then the ones of the table of contents."""
        self.ensure_one()
        template = self.sudo().attachment_id.construction_book_key_template_id
        if not template:
            return None
        if self.task_id:
            values = self.task_id._book_key_fields()
        else:
            values = self.book_id.project_id._book_key_fields(template)
        values.update({
            "cod_document": self.code or "",
            "data_document": self.date.strftime("%d.%m.%Y") if self.date else "",
        })
        return values

    def _check_before_generation(self):
        """Hook: refuse the generation (UserError) when a document cannot go into the book."""
        return True

    def _fill_rows(self):
        """Rows of the tables of the document (``{list: [{column: value}]}``), with its keys."""
        self.ensure_one()
        template = self.sudo().attachment_id.construction_book_key_template_id
        if not template:
            return {}
        if self.task_id:
            return self.task_id._book_key_rows()
        return self.book_id.project_id._book_key_rows(template)

    def _generation_warnings(self):
        """Hook: what the site manager should know before the generation (it still runs): the
        required keys of the key-template documents that have no value."""
        warnings = []
        for line in self:
            missing = line._missing_keys()
            if missing:
                warnings.append(_("%(doc)s (%(where)s): %(keys)s", doc=line.name,
                                  where=line.task_id.name or line.book_id.project_id.name, keys=", ".join(missing)))
        return warnings

    def _missing_keys(self):
        """Labels of the required keys of a key-template document that have no value."""
        self.ensure_one()
        template = self.sudo().attachment_id.construction_book_key_template_id
        if not template:
            return []
        if self.task_id:
            lines = self.task_id.sudo().book_key_value_ids
        else:
            lines = self.book_id.project_id._book_key_lines(template)
        return lines.filtered(lambda v: v.required and v.origin == "missing").mapped("label")

    preview_attachment_id = fields.Many2one("ir.attachment", string="Preview", readonly=True, copy=False)

    def action_preview(self):
        """A preview of the document as it goes into the book (filled by the server), in the
        background: the requester is notified when it is ready."""
        self.ensure_one()
        self.book_id.check_access("read")
        if not self.allowed:
            raise UserError(_("%s cannot go into the construction book (file type).", self.name))
        self.env["construction.book.server"]._check_configured()
        generation = self.env["construction.book.generation"].sudo().create({
            "book_id": self.book_id.id,
            "kind": "preview",
            "preview_line_id": self.id,
            "requested_by_id": self.env.uid,
            "storage": "odoo",
        })
        generation._snapshot()
        self.env.ref("construction_site_book.ir_cron_construction_book_generation")._trigger()
        return {"type": "ir.actions.client", "tag": "display_notification", "params": {
            "type": "info", "message": _("Preview of %s requested: you are notified when it is ready.", self.name)}}

    def action_open_preview(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": f"/construction_site_book/preview/{self.id}", "target": "new"}

    def action_open_attachment(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": f"/construction_site_book/document/{self.id}",
                "target": "new"}
