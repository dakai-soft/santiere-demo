# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestConnection(TransactionCase):
    """The API key is obtained from the conversion server, next to its address: never typed."""

    def setUp(self):
        super().setUp()
        self.params = self.env["ir.config_parameter"].sudo()
        self.params.set_param("construction_site_book.server_url", "https://convert.example.com")
        self.params.set_param("construction_site_book.server_token", "")
        self.calls = []
        self.answers = []
        Server = type(self.env["construction.book.server"])
        self.patch(Server, "enroll", lambda _s, payload: self.calls.append(("enroll", payload)) or self.answers.pop(0))
        self.patch(Server, "enroll_status",
                   lambda _s, eid, token: self.calls.append(("status", eid, token)) or self.answers.pop(0))
        self.channel = self.env.ref("construction_site_book.channel_conversion_server")
        self.patch(Server, "whoami", lambda _s: {"tenant": {"id": 1, "name": "Constructii SRL"},
                                                  "license": {"valid_until": "2027-12-31"}})

    def _approved(self):
        return {"status": "approved", "api_key": "dg_live_abc", "client": "Constructii SRL",
                "license": {"valid_until": "2027-12-31"}}

    def test_request_approved_later(self):
        self.answers = [{"enrollment_id": "e1", "poll_token": "p1", "status": "pending"}]
        settings = self.env["res.config.settings"].create({})
        settings.action_construction_book_connect()
        payload = self.calls[0][1]
        self.assertTrue(payload["webhook_url"].endswith("/construction_site_book/docgate/webhook"))
        token = self.params.get_param("construction_site_book.endpoint_token")
        self.assertEqual(payload["webhook_token"], token, "The notification token goes with the request.")
        self.assertEqual(payload["odoo"]["database"], self.env.cr.dbname)
        self.assertEqual(self.params.get_param("construction_site_book.connection_state"), "pending")
        self.assertFalse(self.params.get_param("construction_site_book.server_token"))
        self.answers = [{"status": "pending"}]
        self.env["construction.book.generation"]._cron_process()
        self.assertEqual(self.params.get_param("construction_site_book.connection_state"), "pending")
        self.answers = [self._approved()]
        self.env["construction.book.generation"]._cron_process()
        self.assertEqual(self.calls[-1], ("status", "e1", "p1"))
        self.assertEqual(self.params.get_param("construction_site_book.server_token"), "dg_live_abc")
        self.assertEqual(self.params.get_param("construction_site_book.endpoint_state"), "registered",
                         "Registered by the server at the approval.")
        self.assertEqual(self.params.get_param("construction_site_book.connected_as"),
                         "Constructii SRL, licence valid until 2027-12-31")
        self.assertEqual(self.params.get_param("construction_site_book.license_valid_until"), "2027-12-31")
        self.assertEqual(self.params.get_param("construction_site_book.connection_state"), "connected")
        self.assertFalse(self.params.get_param("construction_site_book.enroll_token"), "The poll token is dropped.")
        self.assertIn("is active", self.channel.message_ids[0].body)
        self.env["construction.book.generation"]._cron_process()
        self.assertEqual(len(self.calls), 3, "Connected: no more polling.")

    def test_request_already_closed(self):
        """The key was collected before (410): connected when the key is there."""
        from odoo.addons.construction_site_book.models.construction_book_server import ConstructionBookServerError
        self.answers = [{"enrollment_id": "e2", "poll_token": "p2", "status": "pending"}]
        self.env["res.config.settings"].create({}).action_construction_book_connect()
        self.params.set_param("construction_site_book.server_token", "dg_live_old")
        Server = type(self.env["construction.book.server"])

        def closed(_s, eid, token):
            raise ConstructionBookServerError("410: enrollment_closed", retry=False, status=410)
        self.patch(Server, "enroll_status", closed)
        self.env["construction.book.generation"]._cron_process()
        self.assertEqual(self.params.get_param("construction_site_book.connection_state"), "connected")
        self.assertFalse(self.params.get_param("construction_site_book.enroll_id"))

    def test_request_refused(self):
        self.answers = [{"enrollment_id": "e3", "poll_token": "p3", "status": "pending"},
                        {"status": "rejected", "message": "Client necunoscut"}]
        self.env["res.config.settings"].create({}).action_construction_book_connect()
        self.env["construction.book.generation"]._cron_process()
        self.assertEqual(self.params.get_param("construction_site_book.connection_state"), "rejected")
        self.assertIn("Client necunoscut", self.channel.message_ids[0].body)


@tagged("post_install", "-at_install")
class TestEndpoint(TransactionCase):

    def test_register_endpoint_and_jobs_name_the_database(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("construction_site_book.server_url", "https://convert.example.com")
        params.set_param("construction_site_book.server_token", "dg_live_abc")
        params.set_param("construction_site_book.endpoint_registered", "")
        requests_ = []

        class Response:
            def __init__(self, data):
                self.data = data

            def json(self):
                return self.data

        Server = type(self.env["construction.book.server"])
        self.patch(Server, "_request", lambda _s, method, path, auth=True, **kw: requests_.append((method, path, kw.get("json")))
                   or Response({"job_id": "j1", "database": _s.env.cr.dbname}))
        server = self.env["construction.book.server"]
        server.create_job("project.project/1", 2, {"bookmarks": True})
        (method, path, payload), job = requests_
        self.assertEqual((method, path), ("PUT", f"/v1/endpoints/{self.env.cr.dbname}"))
        self.assertTrue(payload["url"].endswith("/construction_site_book/docgate/webhook"))
        token = params.get_param("construction_site_book.endpoint_token")
        self.assertEqual(payload["token"], token)
        self.assertGreaterEqual(len(token), 24)
        self.assertEqual(job[2]["database"], self.env.cr.dbname)
        self.assertNotIn("callback_url", job[2], "Every notification goes to the registered endpoint.")
        server.create_job("project.project/1", 2, {})
        self.assertEqual([r[0] for r in requests_], ["PUT", "POST", "POST"], "Registered once, while the address stays.")
