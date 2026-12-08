# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site Book",
    "summary": "The construction book of a site: the documents chosen and ordered by the site "
               "manager, merged into one PDF with a table of contents by an external conversion "
               "server, asynchronously",
    "version": "19.0.1.2.0",
    "category": "Construction",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": [
        "construction_site",
        "hr",
        "mail",
    ],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/ir.model.access.csv",
        "security/construction_book_security.xml",
        "data/construction_book_data.xml",
        "views/construction_book_views.xml",
        "views/construction_book_config_views.xml",
        "views/project_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
}
