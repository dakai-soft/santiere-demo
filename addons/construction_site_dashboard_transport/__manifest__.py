# Copyright 2026 Dakai SOFT SRL
# License OPL-1 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Transport Occupancy Dashboard",
    "version": "19.0.1.1.2",
    "category": "Productivity/Dashboard",
    "summary": "Transport occupancy charts per construction site: planned vs. effective km.",
    "author": "Dakai SOFT SRL",
    "license": "OPL-1",
    "depends": ["construction_site_dashboard", "construction_site_transport"],
    "data": ["data/dashboards.xml"],
    "installable": True,
    "application": False,
    "auto_install": True,
}
