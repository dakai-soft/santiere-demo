# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Teaches the outline import to plan subcontracting.

The block is registered on the mixin rather than on ``project.task`` so every
entry point that imports an outline -- the project, the task and the wizard --
gets it from one place.
"""

from odoo import _, models
from odoo.exceptions import ValidationError


class ConstructionImportMixin(models.AbstractModel):
    _inherit = "construction.site.import.mixin"

    def _import_sections(self):
        sections = super()._import_sections()
        sections["subcontracting"] = {
            "label": _("Subcontracting"),
            "field": "task_subcontracting_ids",
            "item_field": "product_id",
            "resolver": "_import_resolve_subcontracting",
            "qty_field": "planned_qty",
            # A plain field, not derived from anything, so the price the file
            # names goes straight in and planned_cost follows from it.
            "cost_field": "planned_cost_unit",
            "flag_field": "subcontracting_ok",
        }
        return sections

    def _import_resolve_subcontracting(self, item, spec=None, counters=None):
        """The product the subcontracted work is booked on.

        Same catalogue lookup as a material, and the same refusal: nothing is
        created here either.
        """
        product = self._import_find_product(item["name"], item["row"])
        if product:
            return product
        self._import_check_archived(item)
        raise ValidationError(
            _(
                "Row %(row)s: '%(name)s' is not in the catalogue.\n\nAdd the "
                "subcontracted work as a service product first. The import "
                "never creates products.",
                row=item["row"], name=item["name"],
            )
        )
