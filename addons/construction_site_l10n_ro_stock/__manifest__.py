# Copyright (C) 2023 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site l10n RO Stock",
    "summary": "Locația și operația de consum RO pe depozitul de șantier; "
               "ieșiri de stoc RO validate de Inventar/Utilizator",
    "version": "19.0.0.0.3",
    "category": "Construction",
    "website": "https://dakai.ro",
    "author": "Dakai Soft SRL",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "installable": True,
    "data": [
        "views/project_view.xml",
        # 'views/project_category_views.xml',
    ],
    "depends": [
        "construction_site",
        "l10n_ro_stock",
        "l10n_ro_stock_account",
    ],
}
