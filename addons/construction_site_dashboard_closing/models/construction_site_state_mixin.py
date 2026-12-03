# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class ConstructionSiteStateMixin(models.AbstractModel):
    """Construction site status from its closing (`construction.site.closing`):

    * **Closed**: archived project or final closing (`site_archived`);
    * **Under Warranty**: closing with warranty, or the project is in the *Warranty* stage;
    * **In Execution**: the rest.
    """

    _inherit = "construction.site.state.mixin"

    def _site_closing_join(self, project="p"):
        return f"""
            LEFT JOIN (
                SELECT DISTINCT ON (c.project_id)
                       c.project_id, c.closed_date, c.warranty_end_date,
                       c.closing_type, c.site_archived
                FROM construction_site_closing c
                WHERE c.state = 'closed'
                ORDER BY c.project_id, c.id DESC
            ) closing ON closing.project_id = {project}.id
        """

    def _site_state_sql(self, project="p"):
        stage = self.env.ref("construction_site_closing.project_stage_warranty", raise_if_not_found=False)
        warranty_stage = f" OR {project}.stage_id = {stage.id}" if stage else ""
        return (f"(CASE WHEN NOT {project}.active OR closing.site_archived THEN 'closed'"
                f" WHEN closing.closing_type = 'warranty'{warranty_stage} THEN 'warranty'"
                f" ELSE 'execution' END)")
