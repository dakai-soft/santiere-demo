# Copyright 2026 Dakai SOFT SRL
# License OPL-1 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Profitability Dashboards",
    "version": "19.0.0.1.0",
    "category": "Productivity/Dashboard",
    "summary": "Spreadsheet dashboards (company currency / RON) for construction "
               "site profitability: financial (planned vs actual) and operational "
               "(cost breakdown).",
    "author": "Dakai SOFT SRL",
    "license": "OPL-1",
    "depends": [
        "spreadsheet_dashboard",
        "construction_site",
    ],
    "data": [
        "data/dashboards.xml",
    ],
    "installable": True,
    "application": False,
}
