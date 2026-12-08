# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import io
import re

from odoo.tests import TransactionCase, tagged

try:
    from docx import Document
except ImportError:  # python-docx reads the documents of the test only
    Document = None

KEY = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


@tagged("post_install", "-at_install")
class TestKeyTemplatesRo(TransactionCase):
    def test_every_key_of_the_documents_is_in_its_template(self):
        """The reception reports and the data sheet of HG 273/1994 only use keys of their template."""
        if Document is None:
            self.skipTest("python-docx is not installed")
        templates = self.env["construction.book.key.template"].search(
            [("type_id", "=", self.env.ref("l10n_ro_construction_site_book.book_type_ctc").id)])
        self.assertEqual(len(templates.attachment_ids), 6, "Annexes 1 to 5 and the data sheet of annex 6.")
        for template in templates.filtered("attachment_ids"):
            keys = template._all_keys()
            known = set(keys.mapped("name")) | {
                f"{key.name}.{column.strip()}" for key in keys.filtered("columns") for column in key.columns.split(",")}
            for document in template.attachment_ids:
                docx = Document(io.BytesIO(document.raw))
                text = "\n".join([p.text for p in docx.paragraphs] + [
                    cell.text for table in docx.tables for row in table.rows for cell in row.cells])
                self.assertLessEqual(set(KEY.findall(text)), known, document.name)

    def test_sources_read_the_project(self):
        partner = self.env["res.partner"].create({"name": "Asociația Florilor 12"})
        project = self.env["project.project"].create({"name": "Bloc P+4", "partner_id": partner.id})
        Key = self.env["construction.book.key"]
        for key in Key.search([("template_id.type_id", "=",
                                self.env.ref("l10n_ro_construction_site_book.book_type_ctc").id),
                               ("source", "!=", False)]):
            Key._read_source(key.source, project=project)  # every path of the data exists
        self.assertEqual(Key._read_source("project.partner_id.name", project=project), "Asociația Florilor 12")
        self.assertEqual(Key._read_source("company.name", project=project), project.company_id.name or self.env.company.name)
