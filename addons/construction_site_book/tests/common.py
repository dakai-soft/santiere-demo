# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import base64

from odoo import Command
from odoo.tests import TransactionCase, new_test_user


class FakeServer:
    """The conversion server, in memory: ``pages`` per file name, ``None`` = not convertible."""

    def __init__(self, pages, opis_pages=1):
        self.pages = pages
        self.opis_pages = opis_pages
        self.files = {}
        self.calls = []
        self.state = "created"
        self.assembled = []
        self.deleted = False
        self.fail_next = None
        self.limit_values = {"max_files_per_job": 500, "max_file_mb": 100}
        self.opis = None

    def _call(self, name):
        self.calls.append(name)
        if self.fail_next:
            error, self.fail_next = self.fail_next, None
            raise error

    def limits(self):
        self._call("limits")
        return self.limit_values

    def create_job(self, reference, expected_files, options):
        self._call("create_job")
        self.reference, self.options = reference, options
        return {"job_id": "job-1", "state": "created"}

    def upload_file(self, job_id, file_id, filename, mimetype, stream, sha256):
        self._call("upload")
        self.files[file_id] = filename

    def convert(self, job_id, fill=None):
        self._call("convert")
        self.fill = fill or {}
        self.state = "converted"

    def assemble(self, job_id, order, bookmarks, page_numbers, opis, pdfa="PDF/A-2b"):
        self._call("assemble")
        self.assembled.append(order)
        self.opis = opis
        self.state = "done"

    def _report(self):
        report, page = [], self.opis_pages + 1
        order = self.assembled[-1] if self.assembled else []
        for file_id, filename in self.files.items():
            if file_id == "opis_tpl":
                continue
            pages = self.pages.get(filename)
            entry = {"file_id": file_id, "filename": filename, "pages": pages or 0,
                     "status": "ok" if pages else "failed",
                     "error": None if pages else {"code": "unsupported_format", "message": "Unsupported file"}}
            if pages and file_id in order:
                entry.update(start=page, end=page + pages - 1)
                page += pages
            report.append(entry)
        return report

    def status(self, job_id):
        self._call("status")
        report = self._report()
        total = self.opis_pages + sum(entry["pages"] for entry in report if entry.get("start"))
        return {"state": self.state, "files": report, "opis": {"pages": self.opis_pages}, "error": None,
                "result": {"url": "https://convert.example.com/d/token", "expires_at": "2026-12-31T00:00:00Z",
                           "pages": total, "pdfa": "PDF/A-2b"}}

    def download(self, job_id):
        self._call("download")
        return b"%PDF-1.4 book"

    def delete(self, job_id):
        self.deleted = True

    def file_pdf(self, job_id, file_id):
        self._call("file_pdf")
        return b"%PDF-1.4 preview"

    def link(self, job_id, ttl_hours=168):
        self._call("link")
        return {"url": "https://convert.example.com/d/new", "expires_at": "2027-01-07T00:00:00Z"}


class BookCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        params = cls.env["ir.config_parameter"].sudo()
        params.set_param("construction_site_book.server_url", "https://convert.example.com")
        params.set_param("construction_site_book.pdfa", False)  # the default: PDF/A-2b
        cls.company = cls.env.company
        cls.company.construction_book_storage = "odoo"
        cls.company.main_task_name = cls.company.main_task_name or "Site management"
        cls.boss = new_test_user(cls.env, "book_boss", groups="base.group_user", email="boss@example.com")
        cls.manager = new_test_user(cls.env, "book_manager", email="manager@example.com",
                                    groups="construction_site.group_construction_team_leader")
        cls.other = new_test_user(cls.env, "book_other", groups="construction_site.group_construction_team_leader")
        boss_employee = cls.env["hr.employee"].create({"name": "Boss", "user_id": cls.boss.id})
        cls.env["hr.employee"].create({"name": "Manager", "user_id": cls.manager.id, "parent_id": boss_employee.id})
        cls.project = cls.env["project.project"].create({
            "name": "Bloc D", "is_construction_site": True, "user_id": cls.manager.id,
            "company_id": cls.company.id})
        cls.task = cls.env["project.task"].create({"name": "Structura", "project_id": cls.project.id})
        cls.site_doc = cls._attach(cls.project, "Autorizatie de construire.pdf")
        cls.task_doc = cls._attach(cls.task, "Proces verbal lucrari ascunse.docx")
        cls.drawing = cls._attach(cls.task, "Plan fundatie.dwg")
        cls.photo = cls._attach(cls.task, "Fotografie armare.jpg")

    @classmethod
    def _attach(cls, record, name):
        return cls.env["ir.attachment"].create({
            "name": name, "datas": base64.b64encode(name.encode()), "res_model": record._name, "res_id": record.id})

    def _book(self):
        self.project.with_user(self.manager).action_open_construction_book()
        return self.project.construction_book_ids

    def _fake(self, pages, opis_pages=1):
        fake = FakeServer(pages, opis_pages)
        Server = type(self.env["construction.book.server"])
        for name in ("limits", "create_job", "upload_file", "convert", "assemble", "status", "download", "delete", "link", "file_pdf"):
            self.patch(Server, name, lambda _self, *args, _name=name, **kwargs: getattr(fake, _name)(*args, **kwargs))
        return fake

    def _run(self):
        # only the generations of the test: the database may hold others
        self.env["construction.book.generation"].search([("project_id", "=", self.project.id)], order="id")._process()
