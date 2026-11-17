# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError

CHECK_RESULTS = [
    ('todo', "To Review"),
    ('reviewed', "Reviewed"),
    ('anomaly', "Anomaly"),
]


class ConstructionSiteClosingCheck(models.Model):
    """One check of a site closing, as account.return.check for a period closing:
    refreshed from the data until a user sets its result by hand."""
    _name = "construction.site.closing.check"
    _description = "Construction Site Closing Check"
    _order = "sequence, id"

    closing_id = fields.Many2one(
        "construction.site.closing", required=True, index=True, ondelete="cascade",
    )
    closing_state = fields.Selection(related="closing_id.state")
    code = fields.Char(required=True)
    sequence = fields.Integer()
    section = fields.Selection(
        [
            ('stock', "Site Stock"),
            ('accounting', "Stock Accounting"),
            ('invoicing', "Invoicing"),
        ],
        required=True,
    )
    name = fields.Char(required=True)
    message = fields.Text()
    result = fields.Selection(CHECK_RESULTS, default='todo', required=True)
    refresh_result = fields.Boolean(
        default=True,
        help="Cleared when a user sets the result by hand: the refresh no longer changes it.",
    )
    approver_ids = fields.Many2many(
        "res.users", string="Reviewed By", readonly=True, context={'active_test': False},
    )
    records_count = fields.Integer(readonly=True)
    action = fields.Json(readonly=True)
    has_action = fields.Boolean(compute="_compute_has_action")

    _code_uniq = models.Constraint(
        "unique(closing_id, code)", "A check appears once per site closing.",
    )

    @api.depends('action')
    def _compute_has_action(self):
        for check in self:
            check.has_action = bool(check.action)

    def _check_closing_is_new(self):
        if any(check.closing_state != 'new' for check in self):
            raise UserError(_("Checks can only be changed while the closing is not validated."))

    def _set_result(self, result):
        """Set the result by hand and log it on the closing, as a period closing does."""
        labels = dict(self._fields['result']._description_selection(self.env))
        for check in self:
            check.closing_id.message_post(body=Markup(
                "<i>%s</i>: %s &#8594; %s"
            ) % (check.name, labels[check.result], labels[result]))
            check.write({
                'result': result,
                'refresh_result': False,
                'approver_ids': [(4, self.env.uid)] if result == 'reviewed' else [(5,)],
            })

    def action_mark_reviewed(self):
        self._check_closing_is_new()
        self._set_result('reviewed')

    def action_reset_result(self):
        """Give the result back to the automatic refresh."""
        self._check_closing_is_new()
        self.write({'refresh_result': True, 'approver_ids': [(5,)]})
        self.closing_id.refresh_checks()

    def action_review(self):
        self.ensure_one()
        return self.action
