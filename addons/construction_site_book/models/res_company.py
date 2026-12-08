# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

DEFAULT_EXTENSIONS = ("pdf,doc,docx,odt,rtf,txt,xls,xlsx,ods,csv,ppt,pptx,odp,"
                      "jpg,jpeg,png,tif,tiff,bmp,gif,webp")


class ResCompany(models.Model):
    _inherit = "res.company"

    construction_book_extensions = fields.Char(
        string="Construction Book File Types", default=DEFAULT_EXTENSIONS,
        help="Extensions of the files that can go into the construction book, separated by "
             "commas. Any other file (drawings, archives...) stays out of it.")
    construction_book_type_id = fields.Many2one(
        "construction.book.type", string="Construction Book Type",
        help="The kind of book of the sites of the company; a localization sets its own.")
    construction_book_storage = fields.Selection(
        [("odoo", "In Odoo"), ("server", "On the conversion server")],
        string="Construction Book Storage", default="odoo", required=True,
        help="Where the generated book is kept: as an attachment in Odoo, or only on the "
             "conversion server, downloaded from its link (depends on the space bought).")

    construction_book_opis_template = fields.Binary(
        string="Table of Contents Template", attachment=True,
        help="Optional DOCX of the table of contents (OPIS): {{santier}}, {{beneficiar}}, {{data}} and a "
             "table row with {{rand.nr}}, {{rand.denumire}}, {{rand.cod}}, {{rand.data}}, {{rand.pagini}}. "
             "Empty: the default template of the conversion server.")
    construction_book_opis_template_name = fields.Char(string="Table of Contents Template Name")

    def _construction_book_extensions(self):
        self.ensure_one()
        return {ext.strip().lower().lstrip(".")
                for ext in (self.construction_book_extensions or "").split(",") if ext.strip()}
