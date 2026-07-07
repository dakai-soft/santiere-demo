# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, tools, _
from odoo.tools import sql as sql_tools


class ConstructionResourcePlanning(models.Model):
    """Combined read-only planning overview.

    The SQL view behind this model is built dynamically from the union
    parts contributed by the installed resource planning bridge modules
    (equipment, employee, transport, subcontracting). Each bridge module
    extends ``_planning_union_parts`` / ``_planning_resource_columns`` /
    ``_planning_source_models`` and the view is rebuilt whenever one of
    them is (un)installed or upgraded.

    Row ids are ``source line id * 10 + tag`` where the tag is unique per
    resource type (1=equipment, 2=employee, 3=transport,
    4=subcontracting), so ids stay stable regardless of the installed
    bridge modules and the source record can be recovered with id // 10.
    """

    _name = "construction.resource.planning"
    _description = "Construction Resource Planning Overview"
    _auto = False
    _order = "date_start, id"

    resource_type = fields.Selection(
        [
            ("equipment", "Equipment"),
            ("employee", "Employee"),
            ("transport", "Transport"),
            ("subcontracting", "Subcontracting"),
        ],
        string="Resource Type",
        readonly=True,
    )
    task_id = fields.Many2one("project.task", string="Task", readonly=True)
    project_id = fields.Many2one("project.project", string="Project", readonly=True)
    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    date_start = fields.Datetime(string="Planned Start", readonly=True)
    date_stop = fields.Datetime(string="Planned End", readonly=True)
    planned_hours = fields.Float(string="Planned Hours", readonly=True)

    # ------------------------------------------------------------------
    # Hooks extended by the resource planning bridge modules
    # ------------------------------------------------------------------
    def _planning_resource_columns(self):
        """Names of the resource specific many2one columns of the view."""
        return []

    def _planning_union_parts(self):
        """Union branches of the view, as a list of dicts with keys:

        - resource_type: value of the ``resource_type`` selection;
        - tag: unique integer used to build the row id;
        - table: source table, aliased ``line`` (``project_task`` is
          always joined as ``t``);
        - date_start / date_stop / planned_hours: SQL expressions;
        - columns: {resource column name: SQL expression} of the
          resource specific columns provided by this branch.
        """
        return []

    def _planning_source_models(self):
        """Mapping resource_type -> model name of the source lines."""
        return {}

    def _planning_resource_name(self):
        """Display name of the resource behind the row."""
        self.ensure_one()
        return ""

    # ------------------------------------------------------------------
    # View definition
    # ------------------------------------------------------------------
    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        resource_columns = self._planning_resource_columns()
        parts = [
            part
            for part in self._planning_union_parts()
            # Defensive: skip branches whose source table is not there
            # (yet), e.g. while modules are being installed.
            if sql_tools.table_exists(self.env.cr, part["table"])
        ]
        selects = []
        for part in parts:
            extra = "".join(
                ",\n                    %s AS %s"
                % (part["columns"].get(column, "NULL::integer"), column)
                for column in resource_columns
            )
            selects.append(
                """
                SELECT
                    line.id * 10 + %(tag)d AS id,
                    '%(resource_type)s' AS resource_type,
                    line.task_id AS task_id,
                    t.project_id AS project_id,
                    line.company_id AS company_id,
                    %(date_start)s AS date_start,
                    %(date_stop)s AS date_stop,
                    %(planned_hours)s AS planned_hours%(extra)s
                FROM %(table)s line
                LEFT JOIN project_task t ON t.id = line.task_id
                """
                % {
                    "tag": part["tag"],
                    "resource_type": part["resource_type"],
                    "date_start": part["date_start"],
                    "date_stop": part["date_stop"],
                    "planned_hours": part["planned_hours"],
                    "extra": extra,
                    "table": part["table"],
                }
            )
        if not selects:
            # No resource planning module installed yet: create an empty
            # view with the right columns so the model stays functional.
            extra = "".join(
                ",\n                    NULL::integer AS %s" % column
                for column in resource_columns
            )
            selects = [
                """
                SELECT
                    NULL::integer AS id,
                    NULL::varchar AS resource_type,
                    NULL::integer AS task_id,
                    NULL::integer AS project_id,
                    NULL::integer AS company_id,
                    NULL::timestamp AS date_start,
                    NULL::timestamp AS date_stop,
                    NULL::double precision AS planned_hours%(extra)s
                WHERE false
                """
                % {"extra": extra}
            ]
        self.env.cr.execute(
            "CREATE OR REPLACE VIEW %s AS (%s)"
            % (self._table, " UNION ALL ".join(selects))
        )

    # ------------------------------------------------------------------
    # Display / navigation
    # ------------------------------------------------------------------
    @api.depends("resource_type", "task_id.name")
    def _compute_display_name(self):
        for rec in self:
            name = rec._planning_resource_name() or _("Resource")
            if rec.task_id:
                name = "%s · %s" % (name, rec.task_id.name)
            rec.display_name = name

    def action_open_source(self):
        """Open the resource consumption line behind this planning row."""
        self.ensure_one()
        model = self._planning_source_models().get(self.resource_type)
        if not model:
            return False
        return {
            "type": "ir.actions.act_window",
            "res_model": model,
            "res_id": self.id // 10,
            "view_mode": "form",
            "target": "new",
        }
