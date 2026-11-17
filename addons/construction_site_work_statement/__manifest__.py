# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site - Deviz & Situații de Lucrări",
    "version": "19.0.3.0.2",
    "summary": "Deviz de lucrări și situații de lucrări periodice pe proiecte "
               "de construcții (HG 907/2016, Legea 10/1995).",
    "description": """
Deviz de lucrări & Situații de lucrări
======================================

Adaugă două documente de deviz specifice construcțiilor din România, generate
din planificarea de resurse existentă pe task-uri (materiale, manoperă, utilaj,
transport, subcontractare):

* **Deviz de lucrări** – ofertă/antemăsurătoare valorică, generabilă pe întreg
  proiectul sau pe o selecție de task-uri, cu aceeași structură ca task-urile.
* **Situație de lucrări** – decont periodic (cumulativ) al cantităților
  executate, cu flux de aprobare pe trei niveluri
  (constructor → diriginte de șantier → beneficiar), conform Legii 10/1995.

Ambele documente sunt modele persistente, completate/extrase prin wizard și
tipăribile ca PDF QWeb.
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
