# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.construction_site_book.tests.common import BookCase


@tagged("post_install", "-at_install")
class TestCartiTehnice(BookCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ctc = cls.env.ref("l10n_ro_construction_site_book.book_type_ctc")
        cls.company.construction_book_type_id = cls.ctc

    def test_structure_of_annex_6(self):
        self.assertEqual([c.code or "" for c in self.ctc.chapter_ids], ["", "A", "B", "C", "D"])
        codes = self.ctc.requirement_ids.mapped("code")
        self.assertEqual(len(codes), 24, "Fișa de date sintetice + pct. 7 a-g, pct. 8 a-f, pct. 9 a-b, pct. 10 a-h.")
        req = {r.code: r for r in self.ctc.requirement_ids}
        self.assertEqual((req["A.b"].stage, req["C.a"].stage, req["D.c"].stage), ("completion", "final", "operation"),
                         "Art. 37 (2): A and B at the completion, C and D at the final reception.")
        self.assertFalse(req["B.d"].mandatory, "'dacă este cazul'")
        reduced = self.env.ref("l10n_ro_construction_site_book.book_type_ctc_reduced")
        self.assertEqual(len(reduced.requirement_ids), 4, "Pct. 11: permit, reception reports, events.")

    def test_book_of_a_romanian_site(self):
        book = self._book()
        self.assertEqual(book.type_id, self.ctc)
        lines = {line.attachment_id: line for line in book.line_ids}
        self.assertEqual(lines[self.site_doc].chapter_id.code, "A", "Site documents: design.")
        self.assertEqual(lines[self.task_doc].chapter_id.code, "B", "Task documents: execution.")
        lines[self.site_doc].requirement_id = self.env.ref("l10n_ro_construction_site_book.ctc_a_b")
        provided = book.checklist_ids.filtered(lambda c: c.state == "provided").mapped("code")
        self.assertEqual(provided, ["A.b"])
        fake = self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 2,
                           "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        self._run()
        rows = {row["denumire"]: row for row in fake.opis["rows"]}
        self.assertEqual(rows["Autorizatie de construire"]["indicativ"], "A1", "Pct. 12: chapter letter and number.")
        self.assertEqual(rows["Proces verbal lucrari ascunse"]["indicativ"], "B1")
        self.assertEqual(rows["Fotografie armare"]["indicativ"], "B2")
