# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ConstructionDevizGenerateWizard(models.TransientModel):
    _name = "construction.deviz.generate.wizard"
    _description = "Generate Work Estimate"

    project_id = fields.Many2one(
        "project.project", string="Project", required=True
    )
    task_ids = fields.Many2many(
        "project.task", string="Tasks",
        domain="[('project_id', '=', project_id)]",
        help="Leave empty to generate the estimate for the whole project.",
    )
    date = fields.Date(string="Date", default=fields.Date.context_today)

    @api.onchange("project_id")
    def _onchange_project_id(self):
        # Drop tasks that no longer belong to the selected project.
        self.task_ids = self.task_ids.filtered(
            lambda t: t.project_id == self.project_id
        )

    def action_generate(self):
        self.ensure_one()
        if not self.project_id.task_ids:
            raise UserError(_("The selected project has no tasks."))
        deviz = self.env["construction.deviz"].create({
            "project_id": self.project_id.id,
            "task_ids": [(6, 0, self.task_ids.ids)],
            "date": self.date,
        })
        deviz.action_generate_lines()
        return {
            "type": "ir.actions.act_window",
            "name": _("Work Estimate"),
            "res_model": "construction.deviz",
            "res_id": deviz.id,
            "view_mode": "form",
            "target": "current",
        }
