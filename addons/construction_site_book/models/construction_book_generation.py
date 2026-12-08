# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""A generation of the construction book, run in the background by a cron.

queued → uploading (one file per request) → converting (server) → assembling (server, with the
table of contents first) → done | failed. The server calls back when a phase ends; the callback
only wakes the cron, the state is always read from the server."""
import base64
import hashlib
import io
import logging
import time

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.modules import module as odoo_module
from odoo.tools import format_date, format_datetime

from .construction_book_server import ConstructionBookServerError

_logger = logging.getLogger(__name__)

ACTIVE_STATES = ("queued", "uploading", "converting", "assembling")
MAX_ATTEMPTS = 5
OPIS_TEMPLATE_FILE_ID = "opis_tpl"
PAGE_NUMBERS = {"format": "{n} / {total}", "position": "bottom-center", "skip_first": 0}
CRON_BUDGET = 240  # seconds per cron run


class ConstructionBookGeneration(models.Model):
    _name = "construction.book.generation"
    _description = "Construction Book Generation"
    _order = "id desc"

    book_id = fields.Many2one("construction.book", required=True, index=True, ondelete="cascade")
    kind = fields.Selection([("book", "Book"), ("preview", "Preview")], default="book", required=True, readonly=True)
    preview_line_id = fields.Many2one("construction.book.line", readonly=True, ondelete="cascade",
                                      help="The document previewed.")
    project_id = fields.Many2one(related="book_id.project_id", store=True)
    company_id = fields.Many2one(related="book_id.company_id", store=True)
    requested_by_id = fields.Many2one("res.users", string="Requested By", required=True, readonly=True)
    date_requested = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    date_done = fields.Datetime(readonly=True)
    state = fields.Selection(
        [("queued", "Queued"), ("uploading", "Sending Documents"), ("converting", "Converting"),
         ("assembling", "Assembling"), ("done", "Done"), ("failed", "Failed"), ("cancelled", "Cancelled")],
        default="queued", required=True, readonly=True)
    storage = fields.Selection(
        [("odoo", "In Odoo"), ("server", "On the conversion server")], required=True, readonly=True)
    documents_version = fields.Integer(readonly=True, help="Version of the documents of the book generated.")
    item_ids = fields.One2many("construction.book.generation.item", "generation_id", readonly=True)
    job_id = fields.Char(readonly=True, copy=False)
    callback_secret = fields.Char(readonly=True, copy=False, groups="base.group_system")
    opis_pages = fields.Integer(string="Table of Contents Pages", readonly=True)
    attempts = fields.Integer(readonly=True)
    pages = fields.Integer(readonly=True)
    result_attachment_id = fields.Many2one("ir.attachment", string="Book", readonly=True)
    result_url = fields.Char(string="Download Link", readonly=True)
    result_expires = fields.Datetime(string="Link Expires", readonly=True)
    error = fields.Text(readonly=True)

    @api.depends("date_requested", "state")
    def _compute_display_name(self):
        states = dict(self._fields["state"]._description_selection(self.env))
        for generation in self:
            generation.display_name = f"{format_datetime(self.env, generation.date_requested)} - {states.get(generation.state)}"

    # ------------------------------------------------------------------
    # Start
    # ------------------------------------------------------------------
    def _snapshot(self):
        """The documents of the book at the start: later changes wait for the next generation."""
        self.ensure_one()
        lines = self.preview_line_id or self.book_id.line_ids.filtered("included").sorted(
            lambda line: (line.chapter_id.sequence, line.chapter_id.id, line.sequence, line.id))
        self.env["construction.book.generation.item"].create([{
            "generation_id": self.id,
            "line_id": line.id,
            "file_id": f"d{index:04d}",
            "sequence": index,
            **_fill_vals(line._fill_fields(), line._fill_rows()),
        } for index, line in enumerate(lines, start=1)])

    def action_cancel(self):
        for generation in self.filtered(lambda g: g.state in ACTIVE_STATES):
            if generation.job_id:
                self.env["construction.book.server"].delete(generation.job_id)
            generation.state = "cancelled"
        return True

    # ------------------------------------------------------------------
    # Background processing
    # ------------------------------------------------------------------
    @api.model
    def _cron_process(self):
        server = self.env["construction.book.server"]
        try:
            server._poll_enrollment()  # a request of access waiting for the operator
        except ConstructionBookServerError as error:
            _logger.warning("Conversion server, request of access: %s", error)
        self.search([("state", "in", ACTIVE_STATES)], order="id")._process()

    def _process(self):
        deadline = time.monotonic() + CRON_BUDGET
        for generation in self.filtered(lambda g: g.state in ACTIVE_STATES):
            while time.monotonic() < deadline:
                if not generation._lock():
                    break  # another cron run holds it
                if generation.state not in ACTIVE_STATES:
                    break
                try:
                    progressed = generation._step()
                    generation.attempts = 0
                except ConstructionBookServerError as error:
                    progressed = generation._on_server_error(error)
                generation._commit()
                if not progressed:
                    break

    def _lock(self):
        """Lock the row until the next commit; two cron runs must not both create the job."""
        self.ensure_one()
        self.env.cr.execute(
            "SELECT id FROM construction_book_generation WHERE id = %s FOR UPDATE SKIP LOCKED", [self.id])
        if not self.env.cr.fetchone():
            return False
        self.invalidate_recordset()  # what the other run committed
        return True

    def _commit(self):
        # each file sent stays sent if the cron is interrupted; never inside the tests
        if not odoo_module.current_test:
            self.env["ir.cron"]._commit_progress()

    def _on_server_error(self, error):
        self.ensure_one()
        _logger.warning("Construction book generation %s: %s", self.id, error)
        if error.status == 404 and self.job_id and self.attempts < MAX_ATTEMPTS:
            # the server lost the job (restarted, expired): start it again, every file sent again
            self.attempts += 1
            self.item_ids.write({"uploaded": False})
            self.write({"job_id": False, "state": "queued"})
            return True
        if error.retry and self.attempts < MAX_ATTEMPTS:
            self.attempts += 1
            return False
        return self._fail(str(error))

    def _step(self):
        """One step of the generation; ``False`` while waiting for the server."""
        self.ensure_one()
        return getattr(self, f"_step_{self.state}")()

    def _server(self):
        return self.env["construction.book.server"]

    def _step_queued(self):
        self._check_limits(self._server().limits())
        job = self._server().create_job(
            reference=(f"preview:construction.book.line/{self.preview_line_id.id}" if self.kind == "preview"
                       else f"{self.project_id._name}/{self.project_id.id}"),
            expected_files=len(self.item_ids) + bool(self.kind == "book" and self._opis_template()),
            options={"bookmarks": True, "on_error": "skip", "page_numbers": PAGE_NUMBERS,
                     "sheet_fit": "width", "pdfa": self._pdfa()},
        )
        self.write({"job_id": job["job_id"], "state": "uploading"})
        return True

    def _check_limits(self, limits):
        """The limits of the licence, before sending anything."""
        max_files = limits.get("max_files_per_job")
        if max_files and len(self.item_ids) + 1 > max_files:
            raise ConstructionBookServerError(
                _("The book has %(count)s documents; the conversion server accepts %(max)s per book.",
                  count=len(self.item_ids), max=max_files), retry=False)
        max_mb = limits.get("max_file_mb")
        if max_mb:
            too_big = self.item_ids.filtered(lambda i: (i.attachment_id.sudo().file_size or 0) > max_mb * 1024 * 1024)
            if too_big:
                raise ConstructionBookServerError(
                    _("Files over %(max)s MB, refused by the conversion server: %(files)s",
                      max=max_mb, files=", ".join(too_big.mapped("name"))), retry=False)

    def _pdfa(self):
        """PDF/A-2b (archiving) unless the settings ask for a plain PDF (``none``)."""
        return self.env["ir.config_parameter"].sudo().get_param("construction_site_book.pdfa") or "PDF/A-2b"

    def _opis_template(self):
        company = self.company_id or self.env.company
        return company.sudo().construction_book_opis_template

    def _step_uploading(self):
        for item in self.item_ids.filtered(lambda i: not i.uploaded):
            attachment = item.attachment_id.sudo()
            data = attachment.raw or b""
            self._server().upload_file(self.job_id, item.file_id, attachment.name, attachment.mimetype,
                                       io.BytesIO(data), hashlib.sha256(data).hexdigest())
            item.uploaded = True
            self._commit()
        template = self.kind == "book" and self._opis_template()
        if template:
            data = base64.b64decode(template)
            self._server().upload_file(self.job_id, OPIS_TEMPLATE_FILE_ID, "opis.docx",
                                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                       io.BytesIO(data), hashlib.sha256(data).hexdigest())
        fill = {item.file_id: {"fields": item.fill_fields or {}, **({"rows": item.fill_rows} if item.fill_rows else {})}
                for item in self.item_ids if item.is_template}
        self._server().convert(self.job_id, fill=fill or None)
        self.state = "converting"
        return True

    def _step_converting(self):
        status = self._server().status(self.job_id)
        if status.get("state") == "failed":
            return self._fail(_error_text(status.get("error")) or _("The conversion failed."))
        if status.get("state") not in ("converted", "assembling", "done"):
            return False
        self._apply_report(status)
        if self.kind == "preview":
            return self._finish_preview()
        documents = self.item_ids.filtered(lambda i: i.status == "ok")
        if not documents:
            return self._fail(_("No document could be converted."))
        self._server().assemble(
            self.job_id,
            order=documents.mapped("file_id"),
            bookmarks={item.file_id: item.name for item in documents},
            page_numbers=PAGE_NUMBERS,
            opis=self._opis_data(),
            pdfa=self._pdfa(),
        )
        self.state = "assembling"
        return True

    def _step_assembling(self):
        status = self._server().status(self.job_id)
        if status.get("state") == "failed":
            return self._fail(_error_text(status.get("error")) or _("The assembly failed."))
        if status.get("state") != "done":
            return False
        self._apply_report(status)
        self._finish(status.get("result") or {})
        return True

    def _apply_report(self, status):
        """Pages and status of each document; after the assembly, its place in the book (the
        table of contents included)."""
        report = {entry.get("file_id"): entry for entry in status.get("files") or []}
        for item in self.item_ids:
            entry = report.get(item.file_id) or {}
            ok = entry.get("status") == "ok" and entry.get("pages")
            item.write({
                "pages": entry.get("pages") or 0 if ok else 0,
                "status": "ok" if ok else "failed",
                "error": False if ok else (_error_text(entry.get("error")) or _("Not converted.")),
                "page_from": entry.get("start") or 0 if ok else 0,
                "page_to": entry.get("end") or 0 if ok else 0,
                "fill_missing": ", ".join(entry.get("missing_fields") or []) or False,
            })
        self.opis_pages = (status.get("opis") or {}).get("pages") or 0

    def _opis_data(self):
        """The table of contents (OPIS), as data: the server fills the company template (or its
        default one), pages it and puts it first. The failed documents are listed as not included."""
        self.ensure_one()
        project = self.project_id
        rows, per_chapter = [], {}
        for item in self.item_ids.sorted("sequence"):
            code = item.chapter_id.code
            per_chapter[code] = per_chapter.get(code, 0) + 1
            row = {
                "indicativ": f"{code}{per_chapter[code]}" if code else "",
                "file_id": item.file_id,
                "denumire": item.name or "",
                "cod": item.code or "",
                "data": item.date.strftime("%d.%m.%Y") if item.date else "",
                "capitol": item.chapter_id.name or "",
                "capitol_cod": item.chapter_id.code or "",
            }
            if item.status != "ok":
                row["observatii"] = _("not included: %s", item.error or "")
            rows.append(row)
        opis = {
            "bookmark": "OPIS",
            "fields": {
                "santier": project.display_name,
                "beneficiar": project.partner_id.display_name or "",
                "data": fields.Date.context_today(self).strftime("%d.%m.%Y"),
            },
            "rows": rows,
        }
        if self._opis_template():
            opis["template_file_id"] = OPIS_TEMPLATE_FILE_ID
        return opis

    # ------------------------------------------------------------------
    # End
    # ------------------------------------------------------------------
    def _finish(self, result):
        vals = {"state": "done", "date_done": fields.Datetime.now(), "pages": result.get("pages") or 0}
        if self.storage == "odoo":
            pdf = self._server().download(self.job_id)
            attachment = self.env["ir.attachment"].sudo().create({
                "name": _("%(site)s - %(book)s %(date)s.pdf", site=self.project_id.name,
                          book=self.book_id._kind_name(),
                          date=format_date(self.env, fields.Date.context_today(self))),
                "raw": pdf,
                "mimetype": "application/pdf",
                "res_model": "construction.book",
                "res_id": self.book_id.id,
                "construction_book_output": True,
            })
            vals["result_attachment_id"] = attachment.id
            self._server().delete(self.job_id)
        else:
            vals.update(result_url=result.get("url"), result_expires=_parse_datetime(result.get("expires_at")))
        self.write(vals)
        for item in self.item_ids:
            item.line_id.write({
                "pages": item.pages, "page_from": item.page_from, "page_to": item.page_to,
                "conversion_state": item.status, "conversion_error": item.error,
                "fill_missing": item.fill_missing,
            })
        self._notify()
        return True

    def _finish_preview(self):
        item = self.item_ids[:1]
        if item.status != "ok":
            return self._fail(item.error or _("The document could not be converted."))
        pdf = self._server().file_pdf(self.job_id, item.file_id)
        line = self.preview_line_id
        old = line.preview_attachment_id
        attachment = self.env["ir.attachment"].sudo().create({
            "name": _("Preview - %s.pdf", line.name),
            "raw": pdf,
            "mimetype": "application/pdf",
            "res_model": "construction.book.line",
            "res_id": line.id,
            "construction_book_output": True,
        })
        line.sudo().write({"preview_attachment_id": attachment.id, "fill_missing": item.fill_missing})
        old.sudo().unlink()
        self._server().delete(self.job_id)
        self.write({"state": "done", "date_done": fields.Datetime.now(), "pages": item.pages,
                    "result_attachment_id": attachment.id})
        self._notify()
        return True

    def _fail(self, error):
        self.write({"state": "failed", "error": error, "date_done": fields.Datetime.now()})
        self._notify()
        return False

    def _download_url(self):
        self.ensure_one()
        if self.result_attachment_id:
            return f"{self.get_base_url()}/web/content/{self.result_attachment_id.id}?download=true"
        return self.result_url

    def _notify(self):
        """The requester, the site manager and his superiors (a preview: the requester only),
        in Odoo and by email, as each one chose in his preferences."""
        self.ensure_one()
        book = self.book_id
        if self.kind == "preview":
            line = self.preview_line_id
            if self.state == "done":
                body = Markup("<p>%s</p>") % _("The preview of %s is ready.", line.name)
                if item_missing := self.item_ids[:1].fill_missing:
                    body += Markup("<p>%s</p>") % _("Left empty: %s.", item_missing)
                body += Markup("<p><a href='%s'>%s</a></p>") % (
                    f"{self.get_base_url()}/construction_site_book/preview/{line.id}", _("Open the preview"))
            else:
                body = Markup("<p>%s</p>") % _("The preview of %(doc)s failed: %(error)s", doc=line.name,
                                               error=self.error or "")
            book.message_post(body=body, partner_ids=self.requested_by_id.partner_id.ids,
                              subtype_xmlid="mail.mt_note")
            return
        if self.state == "done":
            failed = self.item_ids.filtered(lambda i: i.status == "failed")
            body = Markup("<p>%s</p>") % _("%(book)s is ready: %(pages)s pages, %(count)s documents.",
                                          book=self.book_id._kind_name(),
                                          pages=self.pages, count=len(self.item_ids) - len(failed))
            if failed:
                body += Markup("<p>%s</p>") % _("Not included (see the table of contents): %s.",
                                                ", ".join(failed.mapped("name")))
            url = self._download_url()
            if url:
                body += Markup("<p><a href='%s'>%s</a></p>") % (url, _("Download the book"))
        else:
            body = Markup("<p>%s</p>") % _("The generation of the construction book failed: %s", self.error or "")
        book.message_post(body=body, partner_ids=book._notification_partners(self).ids,
                          subtype_xmlid="mail.mt_comment")

    def action_renew_link(self):
        """A new download link from the server (the old one expired)."""
        for generation in self.filtered(lambda g: g.state == "done" and g.storage == "server"):
            link = generation._server().link(generation.job_id)
            generation.sudo().write({"result_url": link.get("url"),
                                     "result_expires": _parse_datetime(link.get("expires_at"))})
        return True

    def action_open_result(self):
        self.ensure_one()
        url = self._download_url()
        return url and {"type": "ir.actions.act_url", "url": url, "target": "new"}


def _fill_vals(fill_fields, fill_rows=None):
    return {"is_template": fill_fields is not None, "fill_fields": fill_fields, "fill_rows": fill_rows or {}}


def _error_text(error):
    if isinstance(error, dict):
        return error.get("message") or error.get("code")
    return error


def _parse_datetime(value):
    if not value:
        return False
    try:
        return fields.Datetime.to_datetime(value.replace("T", " ").split("+")[0].rstrip("Z")[:19])
    except ValueError:
        return False


class ConstructionBookGenerationItem(models.Model):
    """A document of a generation, as it was when the generation started."""

    _name = "construction.book.generation.item"
    _description = "Construction Book Generation Document"
    _order = "sequence, id"

    generation_id = fields.Many2one("construction.book.generation", required=True, index=True, ondelete="cascade")
    line_id = fields.Many2one("construction.book.line", ondelete="set null")
    attachment_id = fields.Many2one(related="line_id.attachment_id")
    file_id = fields.Char(required=True)
    sequence = fields.Integer()
    name = fields.Char(compute="_compute_snapshot", store=True)
    code = fields.Char(compute="_compute_snapshot", store=True)
    date = fields.Date(compute="_compute_snapshot", store=True)
    chapter_id = fields.Many2one("construction.book.chapter", compute="_compute_snapshot", store=True)
    uploaded = fields.Boolean()
    pages = fields.Integer()
    page_from = fields.Integer()
    page_to = fields.Integer()
    status = fields.Selection([("ok", "Included"), ("failed", "Not Included")])
    error = fields.Char()
    is_template = fields.Boolean(help="A template: the server fills it with the values of its keys.")
    fill_fields = fields.Json(help="Values of the keys sent with the template.")
    fill_rows = fields.Json(help="Rows of the tables sent with the template.")
    fill_missing = fields.Char(help="Keys of the template left without a value (server report).")

    @api.depends("line_id")
    def _compute_snapshot(self):
        # stored once, at the creation: the line may change after the start
        for item in self:
            line = item.line_id
            item.name = item.name or line.name
            item.code = item.code or line.code
            item.date = item.date or line.date
            item.chapter_id = item.chapter_id or line.chapter_id
