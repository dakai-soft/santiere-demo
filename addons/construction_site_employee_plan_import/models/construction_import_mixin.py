# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Teaches the outline import to plan manpower.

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
        sections["employee"] = {
            "label": _("Manpower"),
            "field": "task_employee_ids",
            "item_field": "employee_id",
            # A trade is planned long before the person who will work it is
            # known, so the same block takes either.
            "item_fields": {
                "hr.employee": "employee_id",
                "hr.department": "hr_department_id",
            },
            "resolver": "_import_resolve_employee",
            "qty_field": "planned_hours",
            # hourly_cost is derived from the employee or the department, so a
            # value written into it is recomputed away; the price the file
            # names goes where the compute reads it instead.
            "cost_override_field": "unit_cost_override",
            "date_field": "planned_date",
            "flag_field": "employee_ok",
        }
        return sections

    def _import_resolve_employee(self, item, spec=None, counters=None):
        """The employee, or failing that the department, ``item`` names.

        The PIN is read as sudo: it is an ``hr.group_hr_user`` field, and a site
        planner without HR rights would otherwise never match by it.
        """
        name = item["name"]
        if not name:
            raise ValidationError(
                _(
                    "Row %(row)s: a manpower line needs an employee or a "
                    "department.",
                    row=item["row"],
                )
            )
        employee = self.sudo()._import_match(
            "hr.employee", ("name", "barcode", "pin"), name, row=item["row"]
        )
        if employee:
            return employee.with_env(self.env)
        department = self._import_match(
            "hr.department", ("name",), name, row=item["row"]
        )
        if department:
            return department
        raise ValidationError(
            _(
                "Row %(row)s: '%(name)s' is neither an employee nor a "
                "department.\n\nPlan the trade by writing the name of its "
                "department, or the person by their exact name, badge or PIN. "
                "The import never creates employees.",
                row=item["row"], name=name,
            )
        )
