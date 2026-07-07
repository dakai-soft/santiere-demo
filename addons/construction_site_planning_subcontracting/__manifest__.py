# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site Planning - Subcontracting",
    "summary": "Subcontracting planning Gantt for construction sites",
    "description": """
Planning Gantt for the subcontracting lines of construction tasks.

Subcontracting lines are planned on the task horizon: the start/end
dates come from the task (planned start date / deadline, provided by
project_enterprise). Moving a pill in the Gantt reschedules the task
itself. The subcontracting lines also feed the combined planning
overview, with the task allocated hours.

Installed automatically when both Construction Site Resource Planning
and Construction Site Subcontracting are installed.
""",
    "version": "19.0.0.0.1",
    "category": "Construction",
    "website": "https://dakai.ro",
    "author": "Dakai SOFT SRL",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "installable": True,
    "auto_install": True,
    "depends": [
        "construction_site_planning",
        "construction_site_subcontracting",
        "project_enterprise",
    ],
    "data": [
        "views/project_task_subcontracting_views.xml",
        "views/construction_resource_planning_views.xml",
    ],
}
