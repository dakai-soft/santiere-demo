# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site - Closing & Warranty Dashboard",
    "version": "19.0.1.0.2",
    "category": "Productivity/Dashboard",
    "summary": "Construction site status (execution / warranty / closed) from the site closing "
               "and the Construction Sites under Warranty dashboard.",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": [
        "construction_site_dashboard",
        "construction_site_closing",
    ],
    "data": [
        "data/dashboards.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": True,
}
