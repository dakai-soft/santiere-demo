# Copyright 2026 Dakai SOFT SRL
# License OPL-1 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Equipment Occupancy Dashboard",
    "version": "19.0.1.1.2",
    "category": "Productivity/Dashboard",
    "summary": "Equipment occupancy charts per construction site: planned vs. effective hours.",
    "author": "Dakai SOFT SRL",
    "license": "OPL-1",
    "depends": ["construction_site_dashboard", "construction_site_equipment"],
    "data": ["data/dashboards.xml"],
    "installable": True,
    "application": False,
    "auto_install": True,
}
