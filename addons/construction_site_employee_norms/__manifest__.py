# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site Employee Norms",
    "summary": "Generate the labor plan of a task from the material installation norms",
    "description": """
Bridge between the installation norms and the employee planning of the
construction tasks.

Adds a "Plan Labor from Norms" button on the Employees tab of the task:
a wizard turns the total normed hours of the planned materials into
employee planning lines (project.task.employee), optionally split over
several workers. The generated lines carry the planned date and hours,
so they show up in the labor cost and, if installed, in the employee
planning Gantt.

Installed automatically when both Construction Site Installation Norms
(the norm catalog) and Construction Site Employee are installed.
""",
    "version": "19.0.0.0.2",
    "category": "Construction",
    "website": "https://dakai.ro",
    "author": "Dakai SOFT SRL",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "installable": True,
    "auto_install": True,
    "depends": [
        "construction_site_employee",
        "construction_site_norms",
    ],
    "data": [
        "security/ir.model.access.csv",
        "wizard/task_norm_labor_wizard_views.xml",
    ],
}
