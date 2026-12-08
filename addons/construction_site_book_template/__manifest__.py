# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site Book: Document Templates",
    "summary": "The document templates of the tasks go into the construction book with the values of "
               "their keys; the conversion server fills them, Odoo renders nothing",
    "version": "19.0.1.0.0",
    "category": "Construction",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": ["construction_site_book", "construction_site_dynamic_template_renderer"],
    "data": ["views/renderer_views.xml"],
    "auto_install": True,
    "installable": True,
}
