# Copyright 2026 Dakai SOFT SRL
# License OPL-1 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Billing Progress Dashboard",
    "version": "19.0.1.0.0",
    "category": "Productivity/Dashboard",
    "summary": "Dashboard de facturare progresivă (deviz / executat / facturat / "
               "rest) peste situațiile de lucrări și deconturi, cu reprezentări "
               "grafice.",
    "author": "Dakai SOFT SRL",
    "license": "OPL-1",
    "depends": [
        "construction_site_dashboard",
        "construction_site_work_statement",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/dashboards.xml",
    ],
    "installable": True,
    "application": False,
    # Auto-install only when BOTH the dashboard base and the work-statement
    # feature are present, per the suite's modular / auto_install convention.
    "auto_install": True,
}
