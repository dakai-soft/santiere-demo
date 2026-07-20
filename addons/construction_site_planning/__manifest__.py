# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site Resource Planning",
    "summary": "Visual Gantt planning for construction site resources",
    "description": """
Base module for the visual resource planning of construction sites.

Adds a "Planning" menu to the Construction Site app with a combined
read-only Gantt overview. The overview is built dynamically from the
installed resource planning modules:

- construction_site_planning_equipment
- construction_site_planning_employee
- construction_site_planning_transport
- construction_site_planning_subcontracting

Each of them is auto-installed as soon as this module and the matching
resource module (construction_site_equipment, construction_site_employee,
construction_site_transport, construction_site_subcontracting) are both
installed, and brings its own editable planning Gantt.

Scheduling rules:
- start date = the planned consumption date of the resource line;
- end date = start date + allocated hours.
""",
    "version": "19.0.0.0.2",
    "category": "Construction",
    "website": "https://dakai.ro",
    "author": "Dakai SOFT SRL",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "installable": True,
    "depends": [
        "construction_site",
        "web_gantt",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/planning_company_rules.xml",
        "views/construction_resource_planning_views.xml",
        "views/construction_planning_menu.xml",
    ],
}
