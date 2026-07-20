# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models

# Local hour at which a planned consumption starts on its planned date,
# used only as a FALLBACK when no working schedule is available.
PLANNING_DAY_START_HOUR = 8


class ConstructionPlanningMixin(models.AbstractModel):
    """Gantt scheduling behaviour shared by the resource consumption lines.

    The planned start/end are laid out on the WORKING SCHEDULE of the
    resource (resource.calendar): the start is the first working moment
    of the planned date and the allocated hours are spread over the
    working intervals (skipping nights, weekends and global leaves).
    Without a schedule, the line falls back to the planned date at 08:00
    plus the allocated hours in clock time.

    Concrete models provide the planned date / allocated hours through
    the ``_planning_get_*`` / ``_planning_set_*`` hooks, the working
    schedule through ``_planning_calendar``, and re-declare
    ``_compute_planned_dates`` with the proper ``@api.depends``.
    """

    _name = "construction.planning.mixin"
    _description = "Construction Resource Planning Mixin"

    planned_date_start = fields.Datetime(
        string="Planned Start",
        compute="_compute_planned_dates",
        inverse="_inverse_planned_date_start",
        store=True,
        help="Start of the planned consumption: the first working moment "
             "of the planned date, according to the working schedule of "
             "the resource.",
    )
    planned_date_end = fields.Datetime(
        string="Planned End",
        compute="_compute_planned_dates",
        inverse="_inverse_planned_date_end",
        store=True,
        help="End of the planned consumption: the allocated hours spread "
             "over the working schedule (skipping nights, weekends and "
             "leaves). Resizing the pill in the Gantt updates the "
             "allocated hours, counted as working hours.",
    )

    def _planning_calendar(self):
        """Working schedule used to lay out this line on the Gantt."""
        self.ensure_one()
        return (
            self.company_id.resource_calendar_id
            or self.env.company.resource_calendar_id
        )

    def _planning_tz(self, calendar=None):
        self.ensure_one()
        tz_name = (
            (calendar and calendar.tz)
            or self.company_id.partner_id.tz
            or self.env.user.tz
            or "UTC"
        )
        try:
            return pytz.timezone(tz_name)
        except pytz.UnknownTimeZoneError:
            return pytz.utc

    def _planning_day_to_utc(self, day):
        """Fallback start: `day` at PLANNING_DAY_START_HOUR local time,
        as naive UTC."""
        tz = self._planning_tz()
        local_dt = tz.localize(datetime.combine(day, time(hour=PLANNING_DAY_START_HOUR)))
        return local_dt.astimezone(pytz.utc).replace(tzinfo=None)

    def _planning_utc_to_day(self, dt, calendar=None):
        """Return the local date corresponding to the naive UTC datetime."""
        tz = self._planning_tz(calendar)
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
            # A line planned without hours (or with invalid negative
            # hours) is still shown as a 1 hour pill so it does not
            # disappear from the Gantt.
            hours = line._planning_get_hours()
            hours = hours if hours and hours > 0 else 1.0

            start = end = False
            calendar = line._planning_calendar()
            if calendar:
                tz = line._planning_tz(calendar)
                midnight = tz.localize(datetime.combine(day, time.min))
                # plan_hours(0) -> the first working moment at/after the
                # beginning of the planned date.
                start_aware = calendar.plan_hours(0.0, midnight, compute_leaves=True)
                if start_aware:
                    end_aware = calendar.plan_hours(hours, start_aware, compute_leaves=True)
                    if end_aware:
                        start = start_aware.astimezone(pytz.utc).replace(tzinfo=None)
                        end = end_aware.astimezone(pytz.utc).replace(tzinfo=None)
            if not (start and end):
                # No usable working schedule: fall back to clock time.
                start = line._planning_day_to_utc(day)
                end = start + timedelta(hours=hours)
            line.planned_date_start = start
            line.planned_date_end = end

    def _inverse_planned_date_start(self):
        for line in self:
            day = False
            if line.planned_date_start:
                day = line._planning_utc_to_day(
                    line.planned_date_start, line._planning_calendar()
                )
            line._planning_set_date(day)

    def _inverse_planned_date_end(self):
        for line in self:
            if not (line.planned_date_start and line.planned_date_end):
                continue
            calendar = line._planning_calendar()
            if calendar:
                # Only the WORKING hours inside the pill count as
                # allocated hours.
                hours = calendar.get_work_hours_count(
                    line.planned_date_start,
                    line.planned_date_end,
                    compute_leaves=True,
                )
            else:
                delta = line.planned_date_end - line.planned_date_start
                hours = delta.total_seconds() / 3600.0
            hours = round(hours, 2)
            if hours > 0:
                line._planning_set_hours(hours)
