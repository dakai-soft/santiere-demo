# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import base64
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.construction_site_book.models.construction_book_server import ConstructionBookServerError

from .common import BookCase


@tagged("post_install", "-at_install")
class TestConstructionBook(BookCase):

    def test_collect_documents_by_rules(self):
        book = self._book()
        lines = {line.attachment_id: line for line in book.line_ids if not line.display_type}
        self.assertEqual(set(lines), {self.site_doc, self.task_doc, self.drawing, self.photo})
        self.assertEqual(lines[self.task_doc].task_id, self.task, "A task document is on its task.")
        self.assertEqual(lines[self.site_doc].chapter_id, self.env.ref("construction_site_book.chapter_general"))
        self.assertFalse(lines[self.drawing].included, "A drawing is not an allowed file type.")
        self.assertTrue(lines[self.photo].included)
        with self.assertRaises(ValidationError):
            lines[self.drawing].included = True
        lines[self.photo].included = False
        new = self._attach(self.task, "Certificat de calitate.pdf")
        book.action_collect()
        self.assertEqual(len(book.line_ids.filtered(lambda l: not l.display_type)), 5,
                         "Collecting again only adds the new documents.")
        self.assertFalse(lines[self.photo].included, "The choice of the site manager stays.")
        self.assertIn(new, book.line_ids.attachment_id)

    def test_reception_documents_go_on_their_task(self):
        product = self.env["product.product"].create({"name": "Ciment (test)", "type": "consu"})
        picking_type = self.env["stock.picking.type"].search(
            [("code", "=", "incoming"), ("company_id", "=", self.company.id)], limit=1)
        picking = self.env["stock.picking"].create({
            "picking_type_id": picking_type.id, "project_id": self.project.id,
            "location_id": picking_type.default_location_src_id.id,
            "location_dest_id": picking_type.default_location_dest_id.id,
            "move_ids": [Command.create({
                "product_id": product.id, "product_uom_qty": 1, "task_id": self.task.id,
                "location_id": picking_type.default_location_src_id.id,
                "location_dest_id": picking_type.default_location_dest_id.id})],
        })
        certificate = self._attach(picking, "Certificat ciment.pdf")
        book = self._book()
        self.assertNotIn(certificate, book.line_ids.attachment_id, "Only the receptions done.")
        picking.move_ids.quantity = 1
        picking.move_ids.picked = True
        picking._action_done()
        book.action_collect()
        line = book.line_ids.filtered(lambda l: l.attachment_id == certificate)
        self.assertEqual(line.task_id, self.task, "The reception document is on the task of its moves.")
        self.assertEqual(line.chapter_id, self.env.ref("construction_site_book.chapter_material_reception"))

    def test_only_the_site_manager_generates(self):
        book = self._book()
        self._fake({})
        with self.assertRaises(UserError):
            book.with_user(self.other).action_generate()
        book.with_user(self.manager).action_generate()
        self.assertEqual(book.state, "running")
        with self.assertRaises(UserError, msg="One generation at a time."):
            book.with_user(self.manager).action_generate()

    def test_full_generation_stored_in_odoo(self):
        book = self._book()
        book.line_ids.filtered(lambda l: l.attachment_id == self.task_doc).code = "PV-01"
        fake = self._fake({"Autorizatie de construire.pdf": 2, "Proces verbal lucrari ascunse.docx": 3,
                           "Fotografie armare.jpg": None})
        book.with_user(self.manager).action_generate()
        generation = book.last_generation_id
        self.assertEqual(generation.state, "queued")
        self._run()
        self.assertEqual(generation.state, "done")
        self.assertEqual(fake.reference, f"project.project/{self.project.id}")
        self.assertEqual(fake.options["pdfa"], "PDF/A-2b")
        self.assertEqual(fake.calls.count("upload"), 3, "Three documents, one per request; no OPIS file.")
        self.assertNotIn("Plan fundatie.dwg", fake.files.values(), "The drawing never leaves Odoo.")
        lines = {line.attachment_id: line for line in book.line_ids}
        # the server puts the OPIS (1 page) first and gives the place of each document
        self.assertEqual((lines[self.site_doc].page_from, lines[self.site_doc].page_to), (2, 3))
        self.assertEqual((lines[self.task_doc].page_from, lines[self.task_doc].page_to), (4, 6))
        self.assertEqual(lines[self.photo].conversion_state, "failed")
        self.assertEqual(lines[self.photo].conversion_error, "Unsupported file")
        self.assertEqual(len(fake.assembled[-1]), 2, "The failed document is not in the book.")
        rows = fake.opis["rows"]
        self.assertEqual([row["denumire"] for row in rows],
                         ["Autorizatie de construire", "Proces verbal lucrari ascunse", "Fotografie armare"])
        self.assertEqual(rows[1]["cod"], "PV-01")
        self.assertIn("not included", rows[2]["observatii"])
        self.assertEqual(fake.opis["fields"]["santier"], self.project.display_name)
        self.assertNotIn("template_file_id", fake.opis, "No company template: the default one of the server.")
        self.assertTrue(generation.result_attachment_id.construction_book_output)
        self.assertEqual(generation.result_attachment_id.raw, b"%PDF-1.4 book")
        self.assertTrue(fake.deleted, "Kept in Odoo: deleted from the server.")
        self.assertEqual(book.state, "done")
        message = book.message_ids[0]
        self.assertEqual(message.partner_ids, self.manager.partner_id | self.boss.partner_id,
                         "The requester (the site manager) and his superiors.")
        self.assertIn("/web/content/", message.body)
        book.line_ids.filtered(lambda l: not l.display_type)[0].name = "Autorizatie (nr. 12)"
        self.assertEqual(book.state, "outdated", "A change of the documents asks for a new generation.")
        book.action_collect()
        self.assertNotIn(generation.result_attachment_id, book.line_ids.attachment_id,
                         "The generated book is never a document of a book.")

    def test_company_opis_template_and_limits(self):
        self.company.construction_book_opis_template = base64.b64encode(b"docx template")
        book = self._book()
        fake = self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                           "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        self._run()
        self.assertEqual(fake.files["opis_tpl"], "opis.docx")
        self.assertEqual(fake.opis["template_file_id"], "opis_tpl")
        fake.limit_values = {"max_files_per_job": 2}
        book.with_user(self.manager).action_generate()
        self._run()
        self.assertEqual(book.last_generation_id.state, "failed", "Over the limits of the licence.")
        self.assertIn("accepts 2", book.last_generation_id.error)

    def test_kept_on_the_server(self):
        self.company.construction_book_storage = "server"
        book = self._book()
        fake = self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                           "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        self._run()
        generation = book.last_generation_id
        self.assertFalse(generation.result_attachment_id)
        self.assertNotIn("download", fake.calls)
        self.assertFalse(fake.deleted)
        self.assertEqual(generation.result_url, "https://convert.example.com/d/token")
        self.assertIn("convert.example.com/d/token", book.message_ids[0].body)
        generation.with_user(self.manager).action_renew_link()
        self.assertEqual(generation.result_url, "https://convert.example.com/d/new")

    def test_server_errors(self):
        book = self._book()
        fake = self._fake({"Autorizatie de construire.pdf": 1})
        book.with_user(self.manager).action_generate()
        generation = book.last_generation_id
        fake.fail_next = ConstructionBookServerError("503: busy", retry=True)
        self._run()
        self.assertEqual((generation.state, generation.attempts), ("queued", 1), "A busy server is retried later.")
        self._run()
        self.assertEqual(generation.state, "done")
        book.with_user(self.manager).action_generate()
        fake.fail_next = ConstructionBookServerError("401: bad token", retry=False)
        self._run()
        failed = book.last_generation_id
        self.assertEqual(failed.state, "failed")
        self.assertIn("bad token", book.message_ids[0].body, "The failure is notified too.")

    def test_not_configured(self):
        self.env["ir.config_parameter"].sudo().set_param("construction_site_book.server_url", "")
        with self.assertRaises(UserError):
            self._book().with_user(self.manager).action_generate()

    def test_preview_of_one_document(self):
        book = self._book()
        line = book.line_ids.filtered(lambda l: l.attachment_id == self.task_doc)
        fake = self._fake({"Proces verbal lucrari ascunse.docx": 2})
        line.with_user(self.other).action_preview()
        self._run()
        preview = self.env["construction.book.generation"].search([("preview_line_id", "=", line.id)])
        self.assertEqual((preview.kind, preview.state), ("preview", "done"))
        self.assertEqual(fake.reference, f"preview:construction.book.line/{line.id}")
        self.assertEqual(list(fake.files.values()), ["Proces verbal lucrari ascunse.docx"], "Only this document.")
        self.assertNotIn("assemble", fake.calls, "No book, no OPIS.")
        self.assertEqual(line.preview_attachment_id.raw, b"%PDF-1.4 preview")
        self.assertTrue(fake.deleted)
        message = book.message_ids[0]
        self.assertEqual(message.partner_ids, self.other.partner_id, "Only the requester.")
        self.assertFalse(book.generation_ids, "A preview is not a generation of the book.")
        self.assertEqual(book.state, "draft")

    def test_job_lost_by_the_server_starts_again(self):
        book = self._book()
        fake = self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                           "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        generation = book.last_generation_id
        original = fake.status
        lost = []

        def status_once_lost(job_id):
            if not lost:
                lost.append(job_id)
                raise ConstructionBookServerError("404: not_found job not found", retry=False, status=404)
            return original(job_id)
        fake.status = status_once_lost
        self._run()
        self.assertEqual(generation.state, "done", "The job lost by the server was created again.")
        self.assertEqual(fake.calls.count("create_job"), 2)
        self.assertEqual(fake.calls.count("upload"), 6, "Every file sent again.")

    def test_generation_locked_by_another_cron_run(self):
        book = self._book()
        fake = self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                           "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        generation = book.last_generation_id
        Generation = type(generation)
        with patch.object(Generation, "_lock", lambda self: False):
            self._run()
        self.assertEqual(generation.state, "queued", "The other run holds the row: nothing is sent.")
        self.assertNotIn("create_job", fake.calls)
        self._run()
        self.assertEqual(generation.state, "done")
        self.assertEqual(fake.calls.count("create_job"), 1, "One job for one generation.")

    def test_chapters_are_headings_and_order_the_book(self):
        book = self._book()
        general = self.env.ref("construction_site_book.chapter_general")
        execution = self.env.ref("construction_site_book.chapter_execution")
        headings = book.line_ids.filtered("display_type")
        self.assertEqual(headings.chapter_id, book._chapters(), "One heading per chapter of the book.")
        self.assertFalse(any(headings.mapped("included")))
        self.assertEqual(book.state, "draft")
        lines = {line.attachment_id: line for line in book.line_ids if not line.display_type}
        # the site manager drags the photo of the task above the permit, under the heading of the site
        order = book.line_ids.sorted("sequence")
        photo, permit = lines[self.photo], lines[self.site_doc]
        moved = order - photo
        moved = moved[:list(moved).index(permit)] + photo + moved[list(moved).index(permit):]
        version = book.documents_version
        book.write({"line_ids": [(1, line.id, {"sequence": index}) for index, line in enumerate(moved, start=1)]})
        self.assertEqual(photo.chapter_id, general, "Under the heading of the site: in its chapter.")
        self.assertGreater(book.documents_version, version, "The book has to be generated again.")
        self.assertEqual(lines[self.task_doc].chapter_id, execution)
        # to the server: the chapters in their order, then the order of the site manager
        self._fake({"Autorizatie de construire.pdf": 1, "Proces verbal lucrari ascunse.docx": 1,
                    "Fotografie armare.jpg": 1})
        book.with_user(self.manager).action_generate()
        items = book.last_generation_id.item_ids.sorted("sequence")
        self.assertEqual([item.attachment_id for item in items],
                         [self.photo, self.site_doc, self.task_doc],
                         "Chapter of the site first (photo, then permit), then the execution.")
        # a chapter dragged with its documents goes back to the place of its chapter
        execution_rows = book.line_ids.sorted("sequence").filtered(lambda l: l.chapter_id == execution)
        rest = book.line_ids.sorted("sequence") - execution_rows
        book.write({"line_ids": [(1, line.id, {"sequence": index})
                                 for index, line in enumerate(execution_rows + rest, start=1)]})
        self.assertEqual(book.line_ids.sorted("sequence").filtered("display_type").chapter_id, book._chapters())
        self.assertEqual(lines[self.task_doc].chapter_id, execution, "Its documents stay in it.")
        # a heading dragged alone below the documents of its chapter moves none of them
        heading = book.line_ids.filtered(lambda l: l.display_type and l.chapter_id == execution)
        order = book.line_ids.sorted("sequence") - heading
        book.write({"line_ids": [(1, line.id, {"sequence": index})
                                 for index, line in enumerate(order + heading, start=1)]})
        self.assertEqual(lines[self.task_doc].chapter_id, execution, "A dragged heading moves no document.")
        self.assertEqual(lines[self.photo].chapter_id, general)
        self.assertEqual(book.line_ids.sorted("sequence").filtered("display_type").chapter_id, book._chapters(),
                         "The heading goes back to the place of its chapter.")
