# Copyright 2026 Dakai SOFT SRL
# License OPL-1 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Resource Planning Dashboard",
    "version": "19.0.1.1.2",
    "category": "Productivity/Dashboard",
    "summary": "Resource occupancy/planning over time (Gantt) per construction site: "
               "planned hours by resource type, over time and per site.",
    "author": "Dakai SOFT SRL",
    "license": "OPL-1",
    "depends": ["construction_site_dashboard", "construction_site_planning"],
    "data": ["data/dashboards.xml"],
    "installable": True,
    "application": False,
    "auto_install": True,
}
