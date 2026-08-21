# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site Planning - Employees",
    "summary": "Employee planning Gantt for construction sites",
    "description": """
Editable planning Gantt for the employee lines of construction tasks.

- start date = the planned date of the employee line, at 08:00
  (company timezone);
- end date = start date + planned hours; resizing the pill in the Gantt
  updates the planned hours (and therefore the planned cost);
- the employee lines also feed the combined planning overview.

Installed automatically when both Construction Site Resource Planning
and Construction Site Employee are installed.
""",
    "version": "19.0.0.0.3",
    "category": "Construction",
    "website": "https://dakai.ro",
    "author": "Dakai SOFT SRL",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "installable": True,
    "auto_install": True,
    "depends": [
        "construction_site_planning",
        "construction_site_employee",
    ],
    "data": [
        "views/project_task_employee_views.xml",
        "views/construction_resource_planning_views.xml",
    ],
}
