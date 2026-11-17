# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site - Field Service Dashboard",
    "version": "19.0.2.0.1",
    "category": "Productivity/Dashboard",
    "summary": "Intervențiile de după recepție pe șantierele devenite Field Service: ore, cost, "
               "facturat, în garanție (Under Warranty) sau facturabile.",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": [
        "construction_site_dashboard",
        "construction_site_dashboard_closing",
        "construction_site_fsm",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rule.xml",
        "views/construction_site_intervention_report_views.xml",
        "data/dashboards.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": True,
}
