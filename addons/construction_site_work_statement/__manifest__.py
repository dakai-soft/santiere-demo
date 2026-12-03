# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Estimates & Work Statements",
    "version": "19.0.3.0.2",
    "summary": "Work estimates (deviz) and periodic work statements (situații "
               "de lucrări) on construction projects (HG 907/2016, "
               "Legea 10/1995).",
    "description": """
Work Estimates & Work Statements
================================

Adds two estimate documents specific to Romanian construction, generated from
the existing resource planning of the tasks (materials, labor, equipment,
transport, subcontracting):

* **Work estimate** (deviz de lucrări) – valued offer/bill of quantities, which
  can be generated for the whole project or for a selection of tasks, with the
  same structure as the tasks.
* **Work statement** (situație de lucrări) – periodic (cumulative) settlement of
  the executed quantities, with a three-level approval flow
  (contractor → site supervisor → beneficiary), according to Legea 10/1995.

Both documents are persistent models, filled/extracted through a wizard and
printable as QWeb PDF.
""",
    "author": "Dakai SOFT SRL",
    "website": "https://dakai.ro",
    "category": "Construction",
    "license": "OPL-1",
    "depends": [
        "construction_site",
        "construction_site_norms",
        "project_cash_flow",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/sequences.xml",
        "reports/paperformat.xml",
        "views/construction_deviz_views.xml",
        "views/construction_work_statement_views.xml",
        "views/project_site_invoice_views.xml",
        "wizard/deviz_generate_views.xml",
        "wizard/work_statement_generate_views.xml",
        "views/project_project_views.xml",
        "views/menus.xml",
        "reports/report_actions.xml",
        "reports/deviz_templates.xml",
        "reports/work_statement_templates.xml",
    ],
    "demo": [
        "demo/demo.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
    "auto_install": False,
}
