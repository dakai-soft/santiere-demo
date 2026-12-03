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
        string="Contracted (Estimate)", compute="_compute_ws_invoicing",
        currency_field="currency_id",
        help="Amount contracted on the task from the confirmed estimates.",
    )
    ws_invoiced_amount = fields.Monetary(
        string="Invoiced (Statements)", compute="_compute_ws_invoicing",
        currency_field="currency_id",
        help="Amount already invoiced on the task (posted customer invoices).",
    )
    remaining_to_invoice = fields.Monetary(
        string="Remaining to Invoice", compute="_compute_ws_invoicing",
        currency_field="currency_id",
        help="Remaining to invoice = contracted − invoiced.",
    )

    def _deviz_labor_rate(self):
        """Hourly labor rate used to value the normed manoperă coupled to
        this task's materials.

        Resolution (per the norm/deviz convention): the rate of the labor
        actually assigned to the task — average of the task's labor lines'
        ``hourly_cost``, each of which already resolves employee → department
        → task on its own. When the task has no labor line, fall back to the
        task-level ``hourly_cost``. Accessed defensively so the module keeps
        working when the employee bridge is not installed (rate = 0 → only
        normed hours are shown, no manoperă value). The lines' ``hourly_cost``
        is an HR field, read as sudo for whoever draws up the deviz."""
        self.ensure_one()
        lines = getattr(self, "task_employee_ids", False)
        if lines:
            rates = [
                l.hourly_cost for l in lines.sudo()
                if getattr(l, "hourly_cost", 0.0)
            ]
            if rates:
                return sum(rates) / len(rates)
        return getattr(self, "hourly_cost", 0.0) or 0.0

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
