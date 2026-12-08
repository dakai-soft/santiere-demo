# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    construction_book_server_url = fields.Char(
        string="Conversion Server URL", config_parameter="construction_site_book.server_url")
    construction_book_server_token = fields.Char(
        string="Conversion Server Token", config_parameter="construction_site_book.server_token")
    construction_book_server_timeout = fields.Integer(
        string="Conversion Server Timeout (s)", config_parameter="construction_site_book.server_timeout",
        default=60)
    construction_book_extensions = fields.Char(
        related="company_id.construction_book_extensions", readonly=False)
    construction_book_storage = fields.Selection(
        related="company_id.construction_book_storage", readonly=False)
    construction_book_opis_template = fields.Binary(
        related="company_id.construction_book_opis_template", readonly=False)
    construction_book_opis_template_name = fields.Char(
        related="company_id.construction_book_opis_template_name", readonly=False)
    construction_book_endpoint_state = fields.Selection(
        [("registered", "Registered"), ("error", "Not registered")], string="Notifications",
        config_parameter="construction_site_book.endpoint_state", readonly=True,
        help="This database is registered at the conversion server, with the token the server sends back on "
             "every notification.")

    def set_values(self):
        super().set_values()
        server = self.env["construction.book.server"]
        if server._config()["url"] and server._config()["token"]:
            try:
                server._register_endpoint()
            except Exception as error:  # the settings are saved anyway; the next job tries again
                self.env["ir.config_parameter"].sudo().set_param("construction_site_book.endpoint_state", "error")
                _logger.warning("Conversion server: endpoint not registered: %s", error)
    construction_book_license_valid_until = fields.Char(
        string="Licence Valid Until", config_parameter="construction_site_book.license_valid_until", readonly=True)
    construction_book_pdfa = fields.Selection(
        [("PDF/A-2b", "PDF/A-2b (archiving)"), ("none", "Plain PDF")], string="Book Format",
        config_parameter="construction_site_book.pdfa", default="PDF/A-2b")
    construction_book_type_id = fields.Many2one(related="company_id.construction_book_type_id", readonly=False)
    construction_book_connected_as = fields.Char(
        string="Connected As", config_parameter="construction_site_book.connected_as", readonly=True)
    construction_book_connection_state = fields.Selection(
        [("pending", "Waiting for approval"), ("connected", "Connected"), ("rejected", "Refused")],
        string="Connection", config_parameter="construction_site_book.connection_state", readonly=True)

    def action_construction_book_connect(self):
        """Save the address, then ask the server for access: the key is saved by itself."""
        self.execute()
        state = self.env["construction.book.server"]._connect()
        message = {
            "approved": self.env._("Connected to the conversion server."),
            "pending": self.env._("Request sent: the connection becomes active when Dakai approves it in the "
                                  "licensing portal; the administrators are notified."),
        }.get(state, self.env._("The request of access was refused."))
        return {"type": "ir.actions.client", "tag": "display_notification", "params": {
            "type": "success" if state in ("approved", "pending") else "warning",
            "message": message, "next": {"type": "ir.actions.client", "tag": "reload"}}}
