# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site Closing",
    "summary": "Close a construction site like an accounting period: checks, review, validation, closing",
    "version": "19.0.1.3.2",
    "category": "Construction",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": [
        "construction_site",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/construction_site_closing_security.xml",
        "data/project_stage_data.xml",
        "views/construction_site_closing_views.xml",
        "views/project_project_views.xml",
    ],
    "installable": True,
}
