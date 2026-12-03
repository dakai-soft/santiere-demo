# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site - Field Service Dashboard",
    "version": "19.0.2.0.2",
    "category": "Productivity/Dashboard",
    "summary": "Interventions after acceptance on construction sites turned Field Service: hours, "
               "cost, invoiced, under warranty or billable.",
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
