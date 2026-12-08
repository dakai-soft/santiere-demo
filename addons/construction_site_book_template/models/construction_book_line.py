# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import _, api, fields, models


class ConstructionBookLine(models.Model):
    _inherit = "construction.book.line"

    is_template = fields.Boolean(compute="_compute_template_keys", compute_sudo=True,
                                 help="A document template: the server fills it with the values of its keys.")
    missing_keys = fields.Char(string="Keys Without Value", compute="_compute_template_keys", compute_sudo=True)

    @api.depends("attachment_id.document_template_id", "task_id")
    def _compute_template_keys(self):
        for line in self:
            fields_ = line._fill_fields()
            line.is_template = fields_ is not None
            template_keys = line.attachment_id.document_template_id.parameter_ids.mapped("key")
            line.missing_keys = ", ".join(sorted(k for k in template_keys if not (fields_ or {}).get(k))) or False

    def _fill_fields(self):
        self.ensure_one()
        template = self.sudo().attachment_id
        if not template.document_template_id or not self.task_id:
            return super()._fill_fields()
        return self.task_id.sudo()._book_template_fields(template)

    def _generation_warnings(self):
        """The keys without a value stay empty in the documents: the site manager is warned."""
        warnings = super()._generation_warnings()
        for line in self.filtered(lambda line: line.is_template and line.missing_keys):
            warnings.append(_("%(doc)s (%(task)s): %(keys)s", doc=line.name, task=line.task_id.name,
                              keys=line.missing_keys))
        return warnings
