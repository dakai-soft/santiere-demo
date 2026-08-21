# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site Installation Norms",
    "summary": "Installation/execution time norm catalog for the construction products",
    "description": """
Catalogue of installation/execution time norms per product.

Extracted from the base module ``construction_site`` so the norm catalog
can be installed (or left out) independently from the construction site
core.

Provides:

* ``construction.product.norm`` - the norm of a product: installation
  time in minutes per unit. A norm without a project belongs to the
  general catalog; a norm with a project overrides the general one on
  that project only (pricelist-like resolution).
* the "Installation Norms" tab and the "Applicable Norms" smart button
  on the construction projects;
* the normed hours (planned vs. done) on the task material lines and
  their totals on the task.

Installed automatically when ``construction_site`` is installed, so
existing databases keep the norm catalog they already use.
""",
    "version": "19.0.1.0.1",
    "category": "Construction",
    "website": "https://dakai.ro",
    "author": "Dakai SOFT SRL",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "installable": True,
    "auto_install": True,
    "depends": [
        "construction_site",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/construction_site_norms_company_rules.xml",
        "views/construction_product_norm_views.xml",
        "views/project_project_views.xml",
        "views/project_task_views.xml",
    ],
}
