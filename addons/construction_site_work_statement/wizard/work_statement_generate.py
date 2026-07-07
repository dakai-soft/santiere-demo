# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ConstructionWorkStatementGenerateWizard(models.TransientModel):
    _name = "construction.work.statement.generate.wizard"
    _description = "Generate Situație de Lucrări"

    project_id = fields.Many2one(
        "project.project", string="Project", required=True
    )
    deviz_id = fields.Many2one(
        "construction.deviz", string="Deviz", required=True,
        domain="[('project_id', '=', project_id), ('state', '=', 'confirmed')]",
    )
    date_from = fields.Date(string="Period From")
    date_to = fields.Date(string="Period To", default=fields.Date.context_today)
    diriginte_id = fields.Many2one("res.partner", string="Site Supervisor")

    @api.onchange("project_id")
    def _onchange_project_id(self):
        if self.deviz_id.project_id != self.project_id:
            self.deviz_id = False

    def action_generate(self):
        self.ensure_one()
        if self.deviz_id.state != "confirmed":
            raise UserError(_(
                "Situațiile de lucrări se pot genera doar dintr-un deviz confirmat."
            ))
        prior_count = self.env["construction.work.statement"].search_count([
            ("deviz_id", "=", self.deviz_id.id),
            ("state", "!=", "cancel"),
        ])
        previous = self.env["construction.work.statement"].search([
            ("deviz_id", "=", self.deviz_id.id),
            ("state", "!=", "cancel"),
        ], order="sequence_no desc, id desc", limit=1)
        statement = self.env["construction.work.statement"].create({
            "project_id": self.project_id.id,
            "deviz_id": self.deviz_id.id,
            "sequence_no": prior_count + 1,
            "previous_statement_id": previous.id or False,
            "date_from": self.date_from,
            "date_to": self.date_to,
            "diriginte_id": self.diriginte_id.id or False,
        })
        statement._generate_lines()
        return {
            "type": "ir.actions.act_window",
            "name": _("Situație de Lucrări"),
            "res_model": "construction.work.statement",
            "res_id": statement.id,
            "view_mode": "form",
            "target": "current",
        }
