# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

SITE_STATE_SELECTION = [
    ("execution", "În execuție"),
    ("warranty", "În garanție"),
    ("closed", "Închis"),
]


class ConstructionSiteStateMixin(models.AbstractModel):
    """Starea șantierului pentru rapoartele SQL, ca filtrul global „Stare șantier”
    să funcționeze la fel în toate dashboard-urile.

    Aici: șantierul arhivat e „Închis”, cel activ „În execuție”. Modulul
    `construction_site_dashboard_closing` suprascrie `_site_state_sql()` și
    `_site_closing_join()` cu închiderea șantierului (recepție, garanție).
    """

    _name = "construction.site.state.mixin"
    _description = "Construction Site State (reports)"

    site_state = fields.Selection(SITE_STATE_SELECTION, string="Stare șantier", readonly=True)

    @property
    def _table_sql(self):
        """Rapoartele citesc din multe tabele (închideri, plăți, garanții, pontaje),
        nu doar cele din `_depends`: totul se scrie în DB înainte de interogare."""
        self.env.flush_all()
        return super()._table_sql

    def _site_closing_join(self, project="p"):
        """LEFT JOIN cu aliasul `closing`: project_id, closed_date, warranty_end_date."""
        return f"""
            LEFT JOIN (
                SELECT NULL::integer AS project_id,
                       NULL::date AS closed_date,
                       NULL::date AS warranty_end_date
                WHERE FALSE
            ) closing ON closing.project_id = {project}.id
        """

    def _site_state_sql(self, project="p"):
        """Expresia SQL a stării; poate folosi aliasul `closing`."""
        return f"(CASE WHEN {project}.active THEN 'execution' ELSE 'closed' END)"
