# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import base64

from odoo.tests import tagged

from odoo.addons.construction_site_book.tests.common import BookCase

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@tagged("post_install", "-at_install")
class TestBookTemplate(BookCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.template_file = cls.env["ir.attachment"].create({
            "name": "PV receptie.docx", "datas": base64.b64encode(b"docx"), "mimetype": DOCX})
        cls.template = cls.env["document.template"].create({
            "name": "PV receptie", "prefix_document": "PV", "attachment_ids": [(6, 0, cls.template_file.ids)]})
        Parameter = cls.env["document.template.parameter"]
        for key in ("beneficiar", "nr_contract", "diriginte"):
            Parameter.create({"document_template_id": cls.template.id, "key": key})
        Parameter.create({"project_project_id": cls.project.id, "key": "beneficiar", "value": "Primaria X"})
        Parameter.create({"project_project_id": cls.project.id, "key": "nr_contract", "value": "1/2026"})
        Parameter.create({"project_task_id": cls.task.id, "key": "nr_contract", "value": "12/2026"})
        cls.env["opis.parameter"].create({
            "task_id": cls.task.id, "name": "PV receptie.docx", "denumire_document_opis": "PV receptie fundatii",
            "cod_document": "PV-07", "document_sablon_id": cls.template_file.id})
        # rendered by Odoo before: not a document of the book any more
        cls.rendered = cls.env["ir.attachment"].create({
            "name": "PV-07_PV_PV receptie fundatii.docx", "datas": base64.b64encode(b"old"),
            "res_model": "project.task", "res_id": cls.task.id, "attachment_source": "processed"})

    def test_template_goes_with_its_keys(self):
        book = self._book()
        line = book.line_ids.filtered(lambda l: l.attachment_id == self.template_file)
        self.assertEqual((line.task_id, line.name, line.code), (self.task, "PV receptie fundatii", "PV-07"))
        self.assertTrue(line.is_template)
        self.assertNotIn(self.rendered, book.line_ids.attachment_id, "No locally rendered document.")
        self.assertEqual(line.missing_keys, "diriginte")
        fake = self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                           "Fotografie armare.jpg": 1, "PV receptie.docx": 2})
        book.with_user(self.manager).action_generate()
        self.assertIn("diriginte", book.message_ids[0].body, "Not blocked: the site manager is warned.")
        self._run()
        item = book.last_generation_id.item_ids.filtered(lambda i: i.line_id == line)
        self.assertEqual(item.fill_fields["diriginte"], "", "Left empty in the document.")
        self.env["document.template.parameter"].create(
            {"project_task_id": self.task.id, "key": "diriginte", "value": "Ing. Pop"})
        line.invalidate_recordset()
        self.assertFalse(line.missing_keys)
        book.with_user(self.manager).action_generate()
        self._run()
        self.assertEqual(book.last_generation_id.state, "done")
        item = book.last_generation_id.item_ids.filtered(lambda i: i.line_id == line)
        self.assertEqual(fake.files[item.file_id], "PV receptie.docx", "The template itself goes to the server.")
        self.assertEqual(item.fill_fields, {
            "beneficiar": "Primaria X", "nr_contract": "12/2026", "diriginte": "Ing. Pop",
            "prefix_document": "PV", "cod_document": "PV-07", "data_document": ""},
            "The site values, the task overriding them, and the OPIS keys.")
        self.assertEqual(set(fake.fill), {item.file_id}, "Only the templates are filled.")

    def test_subtask_inherits_the_keys_of_its_parent(self):
        sub = self.env["project.task"].create({"name": "Etaj 1", "project_id": self.project.id, "parent_id": self.task.id})
        self.env["document.template.parameter"].create({"project_task_id": sub.id, "key": "diriginte", "value": "Ing. Ion"})
        values = sub._book_key_values()
        self.assertEqual(values["nr_contract"], "12/2026", "From the parent task.")
        self.assertEqual(values["beneficiar"], "Primaria X", "From the site.")
        self.assertEqual(values["diriginte"], "Ing. Ion")
