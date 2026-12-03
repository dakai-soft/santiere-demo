# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import fields, models

SITE_STATE_SELECTION = [
    ("execution", "In Execution"),
    ("warranty", "Under Warranty"),
    ("closed", "Closed"),
]


class ConstructionSiteStateMixin(models.AbstractModel):
    """Construction site status for the SQL reports, so that the "Site Status"
    global filter works the same in all dashboards.

    Here: an archived site is "Closed", an active one "In Execution". The
    `construction_site_dashboard_closing` module overrides `_site_state_sql()` and
    `_site_closing_join()` with the site closing (acceptance, warranty).
    """

    _name = "construction.site.state.mixin"
    _description = "Construction Site State (reports)"

    site_state = fields.Selection(SITE_STATE_SELECTION, string="Site Status", readonly=True)

    @property
    def _table_sql(self):
        """The reports read many tables (closings, payments, guarantees, timesheets),
        not only those of `_depends`: everything is flushed to the DB before the query."""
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
        """SQL expression of the status; may use the `closing` alias."""
        return f"(CASE WHEN {project}.active THEN 'execution' ELSE 'closed' END)"
