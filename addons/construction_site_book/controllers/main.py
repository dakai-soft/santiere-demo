# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import hashlib
import hmac
import json
import time

from odoo import http
from odoo.http import request
from odoo.exceptions import AccessError, MissingError


class ConstructionBookCallback(http.Controller):
    """The conversion server calls back when a phase of a job ends. The call only wakes the
    background processing; the state is then read from the server."""

    @http.route("/construction_site_book/callback/<int:generation_id>", type="http", auth="public",
                methods=["POST"], csrf=False, save_session=False)
    def callback(self, generation_id, **kwargs):
        body = request.httprequest.get_data() or b""
        generation = request.env["construction.book.generation"].sudo().browse(generation_id).exists()
        if not generation or not generation.callback_secret:
            return request.make_response("", status=404)
        expected = "sha256=" + hmac.new(generation.callback_secret.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(request.httprequest.headers.get("X-Signature", ""), expected):
            return request.make_response("", status=403)
        # only a wake-up: never write the generation here, the cron may be saving it right now
        # (the server calls back within milliseconds of an assemble)
        request.env.ref("construction_site_book.ir_cron_construction_book_generation").sudo()._trigger()
        return request.make_response("", status=204)


class ConstructionBookDocument(http.Controller):

    @http.route("/construction_site_book/document/<int:line_id>", type="http", auth="user")
    def document(self, line_id, **kwargs):
        """A document of a book, for whoever can read the book (the source record, e.g. a
        reception, may be out of his rights)."""
        line = request.env["construction.book.line"].browse(line_id)
        try:
            line.check_access("read")
            attachment = line.sudo().attachment_id
        except (AccessError, MissingError):
            return request.not_found()
        return request.env["ir.binary"]._get_stream_from(attachment).get_response(as_attachment=True)

    @http.route("/construction_site_book/preview/<int:line_id>", type="http", auth="user")
    def preview(self, line_id, **kwargs):
        line = request.env["construction.book.line"].browse(line_id)
        try:
            line.check_access("read")
            attachment = line.sudo().preview_attachment_id
        except (AccessError, MissingError):
            return request.not_found()
        if not attachment:
            return request.not_found()
        return request.env["ir.binary"]._get_stream_from(attachment).get_response(as_attachment=False)


class DocgateWebhook(http.Controller):
    """Messages of the conversion server for the client (licence expiring, notices of the
    operators): shown to the administrators in the channel *Conversion server*."""

    @http.route("/construction_site_book/docgate/webhook", type="http", auth="public",
                methods=["POST"], csrf=False, save_session=False)
    def webhook(self, **kwargs):
        """Every notification of the server for this database (jobs, licence, notices): the token
        Odoo registered comes back as Bearer and signs the body."""
        body = request.httprequest.get_data() or b""
        headers = request.httprequest.headers
        token = request.env["ir.config_parameter"].sudo().get_param("construction_site_book.endpoint_token")
        bearer = headers.get("Authorization", "")
        if not token or not hmac.compare_digest(bearer, f"Bearer {token}"):
            return request.make_response("", status=401)
        signature = dict(part.split("=", 1) for part in headers.get("X-Docgate-Signature", "").split(",") if "=" in part)
        try:
            stamp = int(signature.get("t", "0"))
        except ValueError:
            stamp = 0
        expected = hmac.new(token.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
        if abs(time.time() - stamp) > 300 or not hmac.compare_digest(signature.get("v1", ""), expected):
            return request.make_response("", status=401)
        try:
            event = json.loads(body)
            assert isinstance(event, dict) and isinstance(event.get("data", {}), dict)
        except (ValueError, AssertionError):
            return request.make_response("", status=400)
        name = event.get("event") or ""
        if name.startswith("job."):
            # only a wake-up: the cron reads the state of the job from the server
            request.env.ref("construction_site_book.ir_cron_construction_book_generation").sudo()._trigger()
        elif name != "ping":
            request.env["construction.book.server"].sudo()._on_server_event(name, event.get("data") or {})
        return request.make_response("", status=204)
