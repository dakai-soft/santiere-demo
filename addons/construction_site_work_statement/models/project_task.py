# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models


class ProjectTask(models.Model):
    """Per-task invoicing evidence, mirroring the project_management pattern:
    the deviz value is the contracted cap, the posted customer invoices give
    what is already invoiced, and the difference is what is left to invoice
    on the next work statement / decont."""

    _inherit = "project.task"

    deviz_contracted_amount = fields.Monetary(
        string="Contracted (Deviz)", compute="_compute_ws_invoicing",
        currency_field="currency_id",
        help="Valoarea contractată pe task din devizele confirmate.",
    )
    ws_invoiced_amount = fields.Monetary(
        string="Invoiced (Statements)", compute="_compute_ws_invoicing",
        currency_field="currency_id",
        help="Valoarea deja facturată pe task (facturi client postate).",
    )
    remaining_to_invoice = fields.Monetary(
        string="Remaining to Invoice", compute="_compute_ws_invoicing",
        currency_field="currency_id",
        help="Rest de facturat = contractat − facturat.",
    )

    def _compute_ws_invoicing(self):
        DevizLine = self.env["construction.deviz.line"]
        AML = self.env["account.move.line"]
        sale_types = self.env["account.move"].get_sale_types()
        for task in self:
            deviz_amount = sum(DevizLine.search([
                ("task_id", "=", task.id),
                ("deviz_id.state", "=", "confirmed"),
            ]).mapped("amount"))
            inv_lines = AML.search([
                ("task_id", "=", task.id),
                ("parent_state", "=", "posted"),
                ("move_id.move_type", "in", sale_types),
                ("display_type", "=", "product"),
            ])
            invoiced = 0.0
            for line in inv_lines:
                sign = 1.0 if line.move_id.move_type == "out_invoice" else -1.0
                invoiced += sign * line.price_subtotal
            task.deviz_contracted_amount = deviz_amount
            task.ws_invoiced_amount = invoiced
            task.remaining_to_invoice = deviz_amount - invoiced
