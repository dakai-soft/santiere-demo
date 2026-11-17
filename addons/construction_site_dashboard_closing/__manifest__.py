# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site - Closing & Warranty Dashboard",
    "version": "19.0.1.0.1",
    "category": "Productivity/Dashboard",
    "summary": "Starea șantierului (execuție / garanție / închis) din închiderea șantierului "
               "și dashboard-ul Șantiere în garanție.",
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
