# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models

# Local hour at which a planned consumption starts on its planned date.
PLANNING_DAY_START_HOUR = 8


class ConstructionPlanningMixin(models.AbstractModel):
    """Gantt scheduling behaviour shared by the resource consumption lines.

    Concrete models provide the planned date / allocated hours through the
    ``_planning_get_*`` / ``_planning_set_*`` hooks and re-declare
    ``_compute_planned_dates`` with the proper ``@api.depends``.
    """

    _name = "construction.planning.mixin"
    _description = "Construction Resource Planning Mixin"

    planned_date_start = fields.Datetime(
        string="Planned Start",
        compute="_compute_planned_dates",
        inverse="_inverse_planned_date_start",
        store=True,
        help="Start of the planned consumption: the planned date at "
             "08:00 (company timezone).",
    )
    planned_date_end = fields.Datetime(
        string="Planned End",
        compute="_compute_planned_dates",
        inverse="_inverse_planned_date_end",
        store=True,
        help="End of the planned consumption: planned start + allocated "
             "hours. Resizing the pill in the Gantt updates the allocated "
             "hours.",
    )

    def _planning_tz(self):
        self.ensure_one()
        tz_name = self.company_id.partner_id.tz or self.env.user.tz or "UTC"
        try:
            return pytz.timezone(tz_name)
        except pytz.UnknownTimeZoneError:
            return pytz.utc

    def _planning_day_to_utc(self, day):
        """Return `day` at PLANNING_DAY_START_HOUR local time, as naive UTC."""
        tz = self._planning_tz()
        local_dt = tz.localize(datetime.combine(day, time(hour=PLANNING_DAY_START_HOUR)))
        return local_dt.astimezone(pytz.utc).replace(tzinfo=None)

    def _planning_utc_to_day(self, dt):
        """Return the local date corresponding to the naive UTC datetime."""
        tz = self._planning_tz()
        return pytz.utc.localize(dt).astimezone(tz).date()

    # ------------------------------------------------------------------
    # Hooks overridden by the concrete models
    # ------------------------------------------------------------------
    def _planning_get_date(self):
        self.ensure_one()
        return self.planned_date

    def _planning_set_date(self, day):
        self.planned_date = day

    def _planning_get_hours(self):
        self.ensure_one()
        return self.planned_hours

    def _planning_set_hours(self, hours):
        self.planned_hours = hours

    # ------------------------------------------------------------------
    # Compute / inverse
    # ------------------------------------------------------------------
    def _compute_planned_dates(self):
        for line in self:
            day = line._planning_get_date()
            if not day:
                line.planned_date_start = False
                line.planned_date_end = False
                continue
            start = line._planning_day_to_utc(day)
            # A line planned without hours (or with invalid negative hours)
            # is still shown as a 1 hour pill so it does not disappear from
            # the Gantt.
            hours = line._planning_get_hours()
            hours = hours if hours and hours > 0 else 1.0
            line.planned_date_start = start
            line.planned_date_end = start + timedelta(hours=hours)

    def _inverse_planned_date_start(self):
        for line in self:
            day = False
            if line.planned_date_start:
                day = line._planning_utc_to_day(line.planned_date_start)
            line._planning_set_date(day)

    def _inverse_planned_date_end(self):
        for line in self:
            if not (line.planned_date_start and line.planned_date_end):
                continue
            delta = line.planned_date_end - line.planned_date_start
            hours = round(delta.total_seconds() / 3600.0, 2)
            if hours > 0:
                line._planning_set_hours(hours)
