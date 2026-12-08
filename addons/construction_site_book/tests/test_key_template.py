# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import base64

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import BookCase


@tagged("post_install", "-at_install")
class TestKeyTemplate(BookCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Beneficiar SA"})
        cls.project.partner_id = cls.partner
        Template = cls.env["construction.book.key.template"]
        cls.common = Template.create({"name": "Common data", "key_ids": [
            (0, 0, {"name": "investitor", "label": "Investor", "level": "project",
                    "source": "project.partner_id.name", "required": True}),
            (0, 0, {"name": "autorizatie_nr", "label": "Permit", "level": "project", "required": True}),
        ]})
        cls.document = cls.env["ir.attachment"].create({
            "name": "PV receptie.docx", "datas": base64.b64encode(b"PK docx"),
            "res_model": "construction.book.key.template"})
        cls.pv = Template.create({"name": "Reception report", "include_ids": [(6, 0, cls.common.ids)],
                                  "attachment_ids": [(6, 0, cls.document.ids)], "key_ids": [
            (0, 0, {"name": "pv_nr", "label": "Report no.", "level": "task", "required": True}),
            (0, 0, {"name": "pv_data", "label": "Report date", "level": "task", "source": "task.date_deadline"}),
            (0, 0, {"name": "membri", "label": "Members", "level": "task", "columns": "nume,autoritate"}),
        ]})

    def _line(self, record, key):
        return record.book_key_value_ids.filtered(lambda line: line.name == key)

    def test_task_gets_the_keys_and_the_documents(self):
        self.task.write({"book_key_template_ids": [(6, 0, self.pv.ids)], "date_deadline": "2026-12-15 10:00:00"})
        self.assertEqual(set(self.task.book_key_value_ids.mapped("name")),
                         {"investitor", "autorizatie_nr", "pv_nr", "pv_data", "membri"}, "With the included template.")
        self.assertEqual(set(self.project.book_key_value_ids.mapped("name")), {"investitor", "autorizatie_nr"},
                         "The project keys are also on the project.")
        copies = self.env["ir.attachment"].search([("res_model", "=", "project.task"), ("res_id", "=", self.task.id),
                                                   ("construction_book_origin_id", "=", self.document.id)])
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies.construction_book_key_template_id, self.pv)
        self.task._sync_book_keys()
        self.assertEqual(len(self.task.book_key_value_ids), 5, "Applied again: nothing doubled.")
        self.assertEqual(self.env["ir.attachment"].search_count(
            [("res_model", "=", "project.task"), ("res_id", "=", self.task.id),
             ("construction_book_origin_id", "=", self.document.id)]), 1)

    def test_values_closest_wins(self):
        self.task.write({"book_key_template_ids": [(6, 0, self.pv.ids)], "date_deadline": "2026-12-15 10:00:00"})
        investor = self._line(self.task, "investitor")
        self.assertEqual((investor.effective_value, investor.origin), ("Beneficiar SA", "source"))
        self.assertEqual(self._line(self.task, "pv_data").effective_value, "15.12.2026")
        self._line(self.project, "investitor").value = "Beneficiar SA (mandatar)"
        self.assertEqual((investor.effective_value, investor.origin), ("Beneficiar SA (mandatar)", "project"))
        child = self.env["project.task"].create({"name": "Sub", "project_id": self.project.id,
                                                 "parent_id": self.task.id,
                                                 "book_key_template_ids": [(6, 0, self.pv.ids)]})
        self._line(self.task, "pv_nr").value = "12"
        self.assertEqual((self._line(child, "pv_nr").effective_value, self._line(child, "pv_nr").origin),
                         ("12", "parent"))
        self._line(child, "pv_nr").value = "13"
        self.assertEqual(self._line(child, "pv_nr").origin, "own")
        self.assertEqual(self._line(child, "autorizatie_nr").origin, "missing")
        self.assertEqual(child.book_key_missing_count, 1, "Only the required permit is missing.")
        with self.assertRaises(ValidationError):
            self.pv.key_ids[0].source = "partner.name"

    def test_book_sends_the_flattened_keys(self):
        self.task.write({"book_key_template_ids": [(6, 0, self.pv.ids)]})
        self._line(self.task, "pv_nr").value = "12"
        book = self._book()
        line = book.line_ids.filtered(lambda l: l.attachment_id.construction_book_origin_id == self.document)
        line.code = "PV-12"
        fields_ = line._fill_fields()
        self.assertEqual(fields_["investitor"], "Beneficiar SA")
        self.assertEqual(fields_["pv_nr"], "12")
        self.assertEqual(fields_["cod_document"], "PV-12")
        self.assertEqual(fields_["autorizatie_nr"], "", "No value: empty in the document.")
        self.assertIsNone(book.line_ids.filtered(lambda l: l.attachment_id == self.site_doc)._fill_fields(),
                          "An ordinary file goes as it is.")
        warnings = line._generation_warnings()
        self.assertTrue(warnings and "Permit" in warnings[0], "The required keys without value are reported.")

    def test_list_keys_go_as_table_rows(self):
        self.task.write({"book_key_template_ids": [(6, 0, self.pv.ids)]})
        self._line(self.task, "membri").value = "ing. Vlad Rusu | Primăria Cluj\n\ning. Dan Pop|ISC\nfără autoritate"
        self.assertEqual(self.task._book_key_rows(), {"membri": [
            {"nume": "ing. Vlad Rusu", "autoritate": "Primăria Cluj"},
            {"nume": "ing. Dan Pop", "autoritate": "ISC"},
            {"nume": "fără autoritate", "autoritate": ""},
        ]}, "One row per line, the columns split by |, empty lines skipped.")
        book = self._book()
        line = book.line_ids.filtered(lambda l: l.attachment_id.construction_book_origin_id == self.document)
        self.assertEqual(len(line._fill_rows()["membri"]), 3)
        self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                    "Fotografie armare.jpg": 1, "PV receptie.docx": 1})
        book.with_user(self.manager).action_generate()
        item = book.last_generation_id.item_ids.filtered(lambda i: i.attachment_id == line.attachment_id)
        self.assertEqual(len(item.fill_rows["membri"]), 3, "The rows go with the document.")


    def test_templates_on_the_project(self):
        """The documents of the site (e.g. the reception reports) are on the project: each template
        keeps its own keys, the shared ones once."""
        final = self.pv.copy({"name": "Final report"})
        self.project.write({"book_key_template_ids": [(6, 0, (self.pv | final).ids)]})
        lines = self.project.book_key_value_ids
        self.assertEqual(len(lines.filtered(lambda v: v.name == "pv_nr")), 2, "One report number per document.")
        self.assertEqual(len(lines.filtered(lambda v: v.name == "investitor")), 1, "The shared key once.")
        self.assertEqual(self.env["ir.attachment"].search_count([
            ("res_model", "=", "project.project"), ("res_id", "=", self.project.id),
            ("construction_book_origin_id", "!=", False)]), 2, "One document per template.")
        lines.filtered(lambda v: v.name == "pv_nr" and v.template_id == self.pv).value = "12"
        lines.filtered(lambda v: v.name == "pv_nr" and v.template_id == final).value = "30"
        book = self._book()
        documents = book.line_ids.filtered(lambda l: l.attachment_id.construction_book_key_template_id)
        self.assertEqual(len(documents), 2, "The documents of the project go to the book.")
        by_template = {l.attachment_id.construction_book_key_template_id: l for l in documents}
        self.assertEqual(by_template[self.pv]._fill_fields()["pv_nr"], "12")
        self.assertEqual(by_template[final]._fill_fields()["pv_nr"], "30")
        self.assertEqual(by_template[final]._fill_fields()["investitor"], "Beneficiar SA")
        self.assertEqual(by_template[self.pv]._missing_keys(), ["Permit"])
        # a task with the same template inherits only the shared keys of the project
        self.task.write({"book_key_template_ids": [(6, 0, self.pv.ids)]})
        self.assertEqual(self._line(self.task, "pv_nr").origin, "missing", "A document key is not shared.")
        self.assertEqual(self._line(self.task, "investitor").effective_value, "Beneficiar SA")
