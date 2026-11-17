# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Teaches the outline import to plan transport.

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
        sections["transport"] = {
            "label": _("Transport"),
            "field": "task_transport_ids",
            "item_field": "transport_id",
            "resolver": "_import_resolve_transport",
            # Transport is planned in kilometres, so the quantity column holds
            # kilometres and the cost column the cost of one.
            "qty_field": "planned_kms",
            # km_cost is derived from the vehicle's own price per kilometre, so
            # a value written into it is recomputed away; the price the file
            # names goes where the compute reads it instead.
            "cost_override_field": "unit_cost_override",
            "date_field": "planned_date",
            "flag_field": "transport_ok",
        }
        return sections

    def _import_resolve_transport(self, item, spec=None, counters=None):
        """The vehicle ``item`` names, by plate or by name."""
        vehicle = self._import_match(
            "fleet.vehicle", ("license_plate", "name"), item["name"],
            row=item["row"],
        )
        if not vehicle:
            raise ValidationError(
                _(
                    "Row %(row)s: '%(name)s' is not a vehicle in the fleet."
                    "\n\nWrite the licence plate, or add the vehicle under "
                    "Fleet first. The import never creates vehicles.",
                    row=item["row"], name=item["name"],
                )
            )
        return vehicle
