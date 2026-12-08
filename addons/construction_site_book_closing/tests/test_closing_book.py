# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.construction_site_book.tests.common import BookCase


@tagged("post_install", "-at_install")
class TestClosingBook(BookCase):

    def _check(self):
        closing = self.env["construction.site.closing"].new({"project_id": self.project.id})
        return closing._check_suite_book()[0]

    def test_closing_needs_the_book_generated(self):
        check = self._check()
        self.assertEqual((check["section"], check["result"]), ("documentation", "anomaly"))
        self.assertIn("never generated", check["message"])
        book = self._book()
        self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                    "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        self.assertIn("being generated", self._check()["message"])
        self._run()
        check = self._check()
        self.assertEqual(check["result"], "reviewed")
        self.assertIn("4 pages", check["message"], "OPIS (1) + three documents.")
        book.line_ids.filtered(lambda l: not l.display_type)[0].included = False
        check = self._check()
        self.assertEqual(check["result"], "anomaly", "Changed after the generation: generate again.")
        self.assertIn("changed", check["message"])

    def test_closing_lists_missing_required_documents(self):
        book_type = self.env["construction.book.type"].create({"name": "Typed"})
        self.env["construction.book.requirement"].create(
            {"type_id": book_type.id, "name": "Reception report", "responsible": "Site supervisor"})
        self.env["construction.book.requirement"].create(
            {"type_id": book_type.id, "name": "Final reception report", "stage": "final"})
        self.company.construction_book_type_id = book_type
        self._book()
        checks = {c["code"]: c for c in self.env["construction.site.closing"].new(
            {"project_id": self.project.id})._check_suite_book()}
        required = checks["construction_book_required"]
        self.assertEqual(required["result"], "anomaly")
        self.assertIn("Reception report (Site supervisor)", required["message"])
        self.assertIn("Final reception report", required["message"], "Definitive closing: the final reception too.")
        warranty = {c["code"]: c for c in self.env["construction.site.closing"].new(
            {"project_id": self.project.id, "closing_type": "warranty"})._check_suite_book()}
        self.assertNotIn("Final reception report", warranty["construction_book_required"]["message"],
                         "With warranty: only what is due at the completion of the works.")

    def test_closing_checks_the_documents_of_the_book_are_filled_in(self):
        import base64
        document = self.env["ir.attachment"].create({
            "name": "PV receptie.docx", "datas": base64.b64encode(b"PK docx"),
            "res_model": "construction.book.key.template"})
        template = self.env["construction.book.key.template"].create({
            "name": "Reception report", "attachment_ids": [(6, 0, document.ids)], "key_ids": [
                (0, 0, {"name": "pv_nr", "label": "Report no.", "level": "task", "required": True}),
                (0, 0, {"name": "investitor", "label": "Investor", "level": "project",
                        "source": "project.partner_id.name", "required": True}),
            ]})
        self.project.write({"book_key_template_ids": [(6, 0, template.ids)],
                            "partner_id": self.env["res.partner"].create({"name": "Beneficiar SA"}).id})
        self._book()

        def keys_check():
            checks = self.env["construction.site.closing"].new({"project_id": self.project.id})._check_suite_book()
            return next(c for c in checks if c["code"] == "construction_book_keys")
        check = keys_check()
        self.assertEqual(check["result"], "anomaly")
        self.assertIn("Report no.", check["message"])
        self.assertNotIn("Investor", check["message"], "Read from the client of the project.")
        self.project.book_key_value_ids.filtered(lambda v: v.name == "pv_nr").value = "12"
        check = keys_check()
        self.assertEqual(check["result"], "reviewed")
        self.assertIn("1 documents", check["message"])
