# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

from .construction_site_state_mixin import SITE_STATE_SELECTION


class ProjectProject(models.Model):
    _inherit = "project.project"

    site_state = fields.Selection(
        SITE_STATE_SELECTION, string="Stare șantier",
        compute="_compute_site_state", search="_search_site_state",
        help="În execuție, în garanție sau închis; folosit de filtrele din dashboard-uri.",
    )

    def _portfolio(self):
        return self.env["construction.site.portfolio.report"].sudo().with_context(active_test=False)

    def _compute_site_state(self):
        states = dict(self._portfolio().search_fetch(
            [("project_id", "in", self.ids)], ["site_state"],
        ).mapped(lambda row: (row.project_id.id, row.site_state)))
        for project in self:
            project.site_state = states.get(project.id, False)

    def _search_site_state(self, operator, value):
        if operator not in ("in", "not in", "=", "!="):
            return NotImplemented
        values = [value] if isinstance(value, str) or not value else list(value)
        rows = self._portfolio().search_fetch([("site_state", "in", list(values))], ["project_id"])
        project_operator = "in" if operator in ("in", "=") else "not in"
        return [("id", project_operator, rows.project_id.ids)]
