# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Romania - Construction Site Book: Cartea tehnică a construcției",
    "summary": "The construction book of Romanian sites: the Cartea tehnică a construcției "
               "(HG 273/1994, annex 6), its chapters A-D and required documents",
    "version": "19.0.1.1.0",
    "category": "Construction",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": ["construction_site_book", "l10n_ro"],
    "data": ["data/construction_book_type_data.xml", "data/construction_book_key_template_data.xml"],
    "post_init_hook": "post_init_hook",
    "auto_install": True,
    "installable": True,
}
