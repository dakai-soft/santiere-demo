# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Teaches the outline import to plan equipment.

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
        sections["equipment"] = {
            "label": _("Equipment"),
            "field": "task_equipment_ids",
            "item_field": "equipment_id",
            "resolver": "_import_resolve_equipment",
            "qty_field": "planned_hours",
            # hour_cost is derived from the machine's own cost, so a value
            # written into it is recomputed away; the price the file names goes
            # where the compute reads it instead.
            "cost_override_field": "unit_cost_override",
            "date_field": "planned_date",
            "flag_field": "equipment_ok",
        }
        return sections

    def _import_resolve_equipment(self, item, spec=None, counters=None):
        """The machine ``item`` names.

        Never created: equipment is an asset with a cost per hour behind it, and
        inventing one would plan a cost of zero.
        """
        equipment = self._import_match(
            "maintenance.equipment", ("name", "serial_no"), item["name"],
            row=item["row"],
        )
        if not equipment:
            raise ValidationError(
                _(
                    "Row %(row)s: '%(name)s' is not registered as equipment."
                    "\n\nAdd the machine under Maintenance first, so the plan "
                    "can use its cost per hour.",
                    row=item["row"], name=item["name"],
                )
            )
        return equipment
