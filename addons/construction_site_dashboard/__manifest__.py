# Copyright 2026 Dakai SOFT SRL
# License OPL-1 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Profitability Dashboards",
    "version": "19.0.0.5.0",
    "category": "Productivity/Dashboard",
    "summary": "Dashboard-uri (moneda companiei) pentru șantiere: portofoliu cu "
               "semafor de risc, profitabilitate pe produs părinte și P&L, "
               "financiar și operațional.",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": [
        "spreadsheet_dashboard",
        "spreadsheet_account",
        "construction_site",
        "project_cash_flow",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rule.xml",
        "views/construction_site_portfolio_report_views.xml",
        "views/construction_site_product_profitability_report_views.xml",
        "views/construction_site_cash_report_views.xml",
        "views/construction_site_material_report_views.xml",
        "data/dashboards.xml",
    ],
    "installable": True,
    "application": False,
}
