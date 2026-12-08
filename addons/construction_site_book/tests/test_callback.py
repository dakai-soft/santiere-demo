# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import hashlib
import hmac
import json
import time

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestCallback(HttpCase):

    def test_callback_signature(self):
        self.env.company.main_task_name = self.env.company.main_task_name or "Site management"
        project = self.env["project.project"].create({"name": "Callback site", "is_construction_site": True,
                                                    "company_id": self.env.company.id})
        book = self.env["construction.book"].create({"project_id": project.id})
        generation = self.env["construction.book.generation"].create({
            "book_id": book.id, "requested_by_id": self.env.uid, "storage": "odoo", "callback_secret": "s3cret"})
        url = f"/construction_site_book/callback/{generation.id}"
        body = json.dumps({"job_id": "job-1", "phase": "converted"}).encode()
        bad = self.url_open(url, data=body, headers={"X-Signature": "sha256=nope"})
        self.assertEqual(bad.status_code, 403)
        signature = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
        cron = self.env.ref("construction_site_book.ir_cron_construction_book_generation")
        triggers = self.env["ir.cron.trigger"].search_count([("cron_id", "=", cron.id)])
        good = self.url_open(url, data=body, headers={"X-Signature": signature})
        self.assertEqual(good.status_code, 204)
        self.assertGreater(self.env["ir.cron.trigger"].search_count([("cron_id", "=", cron.id)]), triggers,
                           "The callback only wakes the cron.")
        self.assertEqual(self.url_open("/construction_site_book/callback/999999", data=body).status_code, 404)

    def test_docgate_webhook(self):
        token = "odoo-endpoint-token-0123456789abcdef"
        self.env["ir.config_parameter"].sudo().set_param("construction_site_book.endpoint_token", token)
        url = "/construction_site_book/docgate/webhook"

        def post(event, bearer=token, key=token, stamp=None):
            body = json.dumps(event).encode()
            stamp = stamp or int(time.time())
            signature = hmac.new(key.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
            return self.url_open(url, data=body, headers={
                "Authorization": f"Bearer {bearer}", "X-Docgate-Signature": f"t={stamp},v1={signature}"})

        channel = self.env.ref("construction_site_book.channel_conversion_server")
        licence = {"event": "license.expiring", "data": {"valid_until": "2026-12-31", "days_left": 30}}
        self.assertEqual(post(licence, bearer="wrong").status_code, 401, "Not the token of Odoo.")
        self.assertEqual(post(licence, key="wrong").status_code, 401, "Body not signed with the token.")
        self.assertEqual(post({"event": "message", "data": {}}, stamp=int(time.time()) - 3600).status_code, 401,
                         "Too old: replayed.")
        self.assertEqual(post({"event": "ping", "data": {"message": "ping"}}).status_code, 204)
        self.assertEqual(post(licence).status_code, 204)
        self.assertEqual(self.env["ir.config_parameter"].sudo().get_param("construction_site_book.license_valid_until"),
                         "2026-12-31")
        self.assertEqual(post({"event": "message", "data": {"title": "Mentenanta", "text": "Duminica 02-04",
                                                             "level": "info"}}).status_code, 204)
        bodies = channel.message_ids.mapped("body")
        self.assertTrue(any("2026-12-31" in body for body in bodies))
        self.assertTrue(any("Mentenanta" in body for body in bodies))
        cron = self.env.ref("construction_site_book.ir_cron_construction_book_generation")
        triggers = self.env["ir.cron.trigger"].search_count([("cron_id", "=", cron.id)])
        job_done = {"event": "job.done", "database": self.env.cr.dbname,
                    "data": {"job_id": "j1", "reference": "project.project/1", "phase": "done", "state": "done"}}
        self.assertEqual(post(job_done).status_code, 204)
        self.assertGreater(self.env["ir.cron.trigger"].search_count([("cron_id", "=", cron.id)]), triggers,
                           "A job notification wakes the cron.")
