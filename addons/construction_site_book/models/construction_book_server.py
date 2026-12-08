# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Client of the conversion server: the only place that knows its API.

Every call is short; the work (conversion, merge) runs on the server, which calls back the
Odoo controller when a phase ends. The job is followed by ``construction.book.generation``."""
import logging
import secrets
from urllib.parse import quote

import requests
from markupsafe import Markup

from odoo import _, api, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class ConstructionBookServerError(Exception):
    """The server refused or failed: ``retry`` tells whether a later call may succeed."""

    def __init__(self, message, retry=True, status=None):
        super().__init__(message)
        self.retry = retry
        self.status = status


class ConstructionBookServer(models.AbstractModel):
    _name = "construction.book.server"
    _description = "Construction Book Conversion Server"

    def _config(self):
        params = self.env["ir.config_parameter"].sudo()
        return {
            "url": (params.get_param("construction_site_book.server_url") or "").rstrip("/"),
            "token": params.get_param("construction_site_book.server_token") or "",
            "timeout": int(params.get_param("construction_site_book.server_timeout") or 60),
        }

    @api.model
    def _check_configured(self):
        if not self._config()["url"]:
            raise UserError(_("The conversion server of the construction book is not set "
                              "(Construction Site settings)."))

    def _request(self, method, path, auth=True, **kwargs):
        config = self._config()
        if not config["url"]:
            raise ConstructionBookServerError(_("The address of the conversion server is not set."), retry=False)
        headers = kwargs.pop("headers", {})
        headers["X-Client-Version"] = self._client_version()
        if auth and config["token"]:
            headers["Authorization"] = f"Bearer {config['token']}"
        try:
            response = requests.request(method, config["url"] + path, headers=headers,
                                        timeout=config["timeout"], **kwargs)
        except requests.RequestException as error:
            raise ConstructionBookServerError(str(error)) from error
        if response.status_code >= 400:
            try:
                body = response.json()
                message = f"{body.get('code') or ''} {body.get('message') or ''} (request {body.get('request_id') or '-'})"
            except ValueError:
                message = response.text
            # 4xx: the request is wrong, retrying does not help (except 408/429)
            retry = response.status_code >= 500 or response.status_code in (408, 429)
            raise ConstructionBookServerError(f"{response.status_code}: {message}"[:500], retry=retry,
                                              status=response.status_code)
        return response

    # ------------------------------------------------------------------
    # Job API
    # ------------------------------------------------------------------
    def limits(self):
        return self._request("GET", "/v1/limits").json()

    def create_job(self, reference, expected_files, options):
        """The job names its database: the server notifies it at the endpoint registered for it."""
        self._ensure_endpoint()
        return self._request("POST", "/v1/jobs", json={
            "reference": reference,
            "database": self.env.cr.dbname,
            "expected_files": expected_files,
            "options": options,
        }).json()

    def upload_file(self, job_id, file_id, filename, mimetype, stream, sha256):
        self._request("PUT", f"/v1/jobs/{job_id}/files/{file_id}", data=stream, headers={
            "Content-Type": mimetype or "application/octet-stream",
            "X-Filename": quote(filename),
            "X-Sha256": sha256,
        })

    def convert(self, job_id, fill=None):
        """``fill``: ``{file_id: {"fields": {key: value}, "rows": {list: [{column: value}]}}}``, the
        templates the server completes (a table row with {{list.column}} repeats per row)."""
        self._request("POST", f"/v1/jobs/{job_id}/convert", json={"fill": fill} if fill else None)

    def assemble(self, job_id, order, bookmarks, page_numbers, opis, pdfa="PDF/A-2b"):
        """The server builds the table of contents (OPIS) from ``opis`` and puts it first."""
        self._request("POST", f"/v1/jobs/{job_id}/assemble", json={
            "order": order, "bookmarks": bookmarks, "page_numbers": page_numbers, "pdfa": pdfa, "opis": opis,
        })

    def status(self, job_id):
        return self._request("GET", f"/v1/jobs/{job_id}").json()

    def download(self, job_id):
        return self._request("GET", f"/v1/jobs/{job_id}/result").content

    def file_pdf(self, job_id, file_id):
        """The PDF of one converted (and filled) file: the preview."""
        return self._request("GET", f"/v1/jobs/{job_id}/files/{file_id}/pdf").content

    def link(self, job_id, ttl_hours=168):
        return self._request("POST", f"/v1/jobs/{job_id}/link", json={"ttl_hours": ttl_hours}).json()

    # ------------------------------------------------------------------
    # Connection: the API key is obtained from the server, never typed
    # ------------------------------------------------------------------
    def enroll(self, payload):
        return self._request("POST", "/v1/enroll", auth=False, json=payload).json()

    def enroll_status(self, enrollment_id, poll_token):
        return self._request("GET", f"/v1/enroll/{enrollment_id}", auth=False,
                             headers={"X-Enroll-Token": poll_token}).json()

    def whoami(self):
        return self._request("GET", "/v1/whoami").json()

    def _params(self):
        return self.env["ir.config_parameter"].sudo()

    # ------------------------------------------------------------------
    # Notifications to Odoo: an endpoint per database, authenticated with a token of Odoo
    # ------------------------------------------------------------------
    def _endpoint_url(self):
        return f"{self.get_base_url()}/construction_site_book/docgate/webhook"

    def _endpoint_token(self):
        params = self._params()
        token = params.get_param("construction_site_book.endpoint_token")
        if not token:
            token = secrets.token_urlsafe(32)
            params.set_param("construction_site_book.endpoint_token", token)
        return token

    @api.model
    def _register_endpoint(self):
        """Tell the server where and how to notify this database (its URL and the token it sends
        back on every notification). Done when the connection is set and before a job, if the
        address changed; the server pings the endpoint right after."""
        params = self._params()
        answer = self._request("PUT", f"/v1/endpoints/{quote(self.env.cr.dbname, safe='')}", json={
            "url": self._endpoint_url(), "token": self._endpoint_token(),
            "headers": {"X-Odoo-Database": self.env.cr.dbname},
        }).json()
        params.set_param("construction_site_book.endpoint_registered", self._endpoint_key())
        params.set_param("construction_site_book.endpoint_state", "registered")
        return answer

    def _endpoint_key(self):
        return f"{self._config()['url']}|{self._endpoint_url()}"

    @api.model
    def _ensure_endpoint(self):
        if self._params().get_param("construction_site_book.endpoint_registered") != self._endpoint_key():
            self._register_endpoint()

    @api.model
    def _connect(self):
        """Ask the server for access. The request goes to the Dakai licensing portal, where Dakai
        approves it; the cron then collects the API key. The notification address of this
        database is registered by the server at the approval, with the token of Odoo."""
        company = self.env.company
        base_url = self.get_base_url()
        answer = self.enroll({
            "company": {"name": company.name, "vat": company.vat or "", "email": company.email or ""},
            "odoo": {"url": base_url, "database": self.env.cr.dbname, "version": "19.0",
                     "client_version": self._client_version()},
            "webhook_url": self._endpoint_url(),
            "webhook_token": self._endpoint_token(),
            "headers": {"X-Odoo-Database": self.env.cr.dbname},
        })
        params = self._params()
        # the same request asked again gets a new poll token: keep the last one
        params.set_param("construction_site_book.enroll_id", answer.get("enrollment_id") or "")
        params.set_param("construction_site_book.enroll_token", answer.get("poll_token") or "")
        params.set_param("construction_site_book.connection_state", "pending")
        if answer.get("api_key"):
            return self._poll_enrollment(answer)
        self.env.ref("construction_site_book.ir_cron_construction_book_generation")._trigger()
        return "pending"

    @api.model
    def _poll_enrollment(self, answer=None):
        """The answer of the portal: the API key comes once, then the request is closed."""
        params = self._params()
        enrollment_id = params.get_param("construction_site_book.enroll_id")
        if not answer:
            if not enrollment_id or params.get_param("construction_site_book.connection_state") != "pending":
                return False
            try:
                answer = self.enroll_status(enrollment_id, params.get_param("construction_site_book.enroll_token"))
            except ConstructionBookServerError as error:
                if error.status in (404, 410):
                    # closed or unknown: the key was already collected, or the request must be made again
                    params.set_param("construction_site_book.connection_state",
                                     "connected" if self._config()["token"] else "")
                    params.set_param("construction_site_book.enroll_id", "")
                    params.set_param("construction_site_book.enroll_token", "")
                    return params.get_param("construction_site_book.connection_state") or "closed"
                raise
        status = answer.get("status")
        if status == "approved" and answer.get("api_key"):
            params.set_param("construction_site_book.server_token", answer["api_key"])
            params.set_param("construction_site_book.connection_state", "connected")
            # registered by the server at the approval, with our token and this database
            params.set_param("construction_site_book.endpoint_registered", self._endpoint_key())
            params.set_param("construction_site_book.endpoint_state", "registered")
            self._refresh_whoami(answer)
            self._post_admin_message(_("The connection to the conversion server is active: %s.",
                                       params.get_param("construction_site_book.connected_as") or "-"))
        elif status == "rejected":
            params.set_param("construction_site_book.connection_state", "rejected")
            self._post_admin_message(_("The request of access to the conversion server was refused: %s",
                                       answer.get("message") or "-"))
        else:
            return status
        params.set_param("construction_site_book.enroll_id", "")
        params.set_param("construction_site_book.enroll_token", "")
        return status

    @api.model
    def _refresh_whoami(self, answer=None):
        """Who the server knows us as, and the licence: shown in the settings."""
        params = self._params()
        try:
            info = self.whoami()
        except ConstructionBookServerError as error:
            _logger.warning("Conversion server, whoami: %s", error)
            info = {"tenant": {"name": (answer or {}).get("client")}, "license": (answer or {}).get("license") or {}}
        licence = info.get("license") or {}
        name = (info.get("tenant") or {}).get("name") or ""
        valid_until = licence.get("valid_until") or ""
        params.set_param("construction_site_book.license_valid_until", valid_until)
        params.set_param("construction_site_book.connected_as", (
            _("%(client)s, licence valid until %(date)s", client=name, date=valid_until) if valid_until
            else _("%s, licence without end date", name)) if name else "")
        return info

    def _client_version(self):
        version = self.env["ir.module.module"].sudo().search(
            [("name", "=", "construction_site_book")], limit=1).installed_version
        return f"construction_site_book {version or ''}".strip()

    def _post_admin_message(self, text):
        self._post_admin_body(Markup("<p>%s</p>") % text)

    # ------------------------------------------------------------------
    # Messages of the server for the client
    # ------------------------------------------------------------------
    @api.model
    def _on_server_event(self, event, data):
        """``license.expiring``: the expiry date is kept for the settings; ``message``: a notice
        of the Dakai operators. Both go to the administrators, in the channel *Conversion server*."""
        if event == "license.expiring":
            self.env["ir.config_parameter"].sudo().set_param(
                "construction_site_book.license_valid_until", data.get("valid_until") or "")
            body = Markup("<p>%s</p>") % _(
                "The licence of the conversion server expires on %(date)s (%(days)s days left): "
                "renew it so the construction books can still be generated.",
                date=data.get("valid_until") or "?", days=data.get("days_left") if data.get("days_left") is not None else "?")
        elif event == "message":
            body = Markup("<p><strong>%s</strong></p><p>%s</p>") % (data.get("title") or _("Conversion server"),
                                                                 data.get("text") or "")
        else:
            _logger.info("Conversion server: event %s ignored", event)
            return False
        self._post_admin_body(body)
        return True

    def _post_admin_body(self, body):
        channel = self.env.ref("construction_site_book.channel_conversion_server").sudo()
        admins = (self.env.ref("construction_site.group_construction_manager").sudo().all_user_ids
                  | self.env.ref("base.group_system").sudo().all_user_ids).filtered(lambda u: not u.share)
        channel._add_members(users=admins, post_joined_message=False)
        channel.message_post(body=body, message_type="comment", subtype_xmlid="mail.mt_comment")

    def delete(self, job_id):
        try:
            self._request("DELETE", f"/v1/jobs/{job_id}")
        except ConstructionBookServerError as error:
            _logger.warning("Construction book job %s not deleted on the server: %s", job_id, error)
