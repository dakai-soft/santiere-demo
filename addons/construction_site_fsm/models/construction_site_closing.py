# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import _, fields, models


class ConstructionSiteClosing(models.Model):
    """Închiderea cu garanție transformă șantierul în proiect Field Service (nativ).

    Intervențiile de după recepție sunt task-uri ale șantierului și apar în
    aplicația Field Service alături de celelalte; cele în garanție se marchează
    cu bifa nativă *Under Warranty* (industry_fsm_sale).
    """

    _inherit = "construction.site.closing"

    fsm_enabled = fields.Boolean(
        "Field Service enabled", readonly=True, copy=False,
        help="The closing turned the site into a Field Service project; reopening undoes it.",
    )

    def _close_site(self):
        super()._close_site()
        project = self.project_id.sudo()
        if self.closing_type == "warranty" and not project.is_fsm:
            project.is_fsm = True
            self.fsm_enabled = True
            self._post_on_project(_("The site is now a Field Service project: interventions are "
                                    "planned as tasks of this project."))

    def _reopen_site(self):
        super()._reopen_site()
        if self.fsm_enabled:
            self.project_id.sudo().is_fsm = False
            self.fsm_enabled = False
