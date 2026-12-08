# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from .common import BookCase


@tagged("post_install", "-at_install")
class TestBookType(BookCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.book_type = cls.env["construction.book.type"].create({"name": "Test book type", "code": "TBT"})
        Chapter = cls.env["construction.book.chapter"]
        cls.chapter_b = Chapter.create({"name": "Execution", "code": "B", "type_id": cls.book_type.id, "sequence": 20})
        Requirement = cls.env["construction.book.requirement"]
        cls.req_pv = Requirement.create({"type_id": cls.book_type.id, "chapter_id": cls.chapter_b.id, "code": "B.1",
                                         "name": "Hidden works reports", "responsible": "Contractor"})
        cls.req_photo = Requirement.create({"type_id": cls.book_type.id, "chapter_id": cls.chapter_b.id, "code": "B.2",
                                            "name": "Photos", "mandatory": False})
        cls.req_permit = Requirement.create({"type_id": cls.book_type.id, "code": "A.1",
                                             "name": "Building permit", "responsible": "Investor"})
        rule = cls.env.ref("construction_site_book.rule_task")
        cls.env["construction.book.rule"].create({
            "name": "Hidden works reports", "sequence": 5, "model_id": rule.model_id.id, "project_path": "project_id",
            "task_path": "id", "name_filter": "Proces verbal", "chapter_id": cls.chapter_b.id,
            "type_ids": [(6, 0, cls.book_type.ids)], "requirement_id": cls.req_pv.id})
        cls.company.construction_book_type_id = cls.book_type

    def test_checklist_of_the_type(self):
        book = self._book()
        self.assertEqual(book.type_id, self.book_type, "The type of the company.")
        states = {c.requirement_id: c.state for c in book.checklist_ids}
        self.assertEqual(states, {self.req_pv: "provided", self.req_photo: "missing", self.req_permit: "missing"})
        line = book.line_ids.filtered(lambda l: l.attachment_id == self.task_doc)
        self.assertEqual((line.requirement_id, line.chapter_id), (self.req_pv, self.chapter_b),
                         "The rule of the type fulfils the requirement.")
        self.assertEqual(book.missing_count, 1, "The optional photos do not count.")
        book.line_ids.filtered(lambda l: l.attachment_id == self.site_doc).requirement_id = self.req_permit
        self.assertEqual(book.missing_count, 0)
        line.included = False
        self.assertEqual(book.missing_count, 1, "Excluded from the book: not provided.")
        self._fake({"Autorizatie de construire.pdf": 1, "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        self.assertIn("Hidden works reports", book.message_ids[0].body, "Warned, not blocked.")

    def test_rules_of_other_types_do_not_apply(self):
        other = self.env["construction.book.type"].create({"name": "Other"})
        self.company.construction_book_type_id = other
        book = self._book()
        line = book.line_ids.filtered(lambda l: l.attachment_id == self.task_doc)
        self.assertFalse(line.requirement_id, "The rule of the test type does not apply.")
        self.assertFalse(book.checklist_ids)
        book.type_id = self.book_type
        self.assertEqual(len(book.checklist_ids), 3, "Changing the type sets its checklist.")
