# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
{
    "name": "Construction Site - Field Service",
    "version": "19.0.2.0.0",
    "category": "Services/Field Service",
    "summary": "La închiderea cu garanție, șantierul devine proiect Field Service: intervențiile "
               "sunt task-uri ale șantierului, cele în garanție cu bifa nativă Under Warranty.",
    "author": "Dakai Soft SRL",
    "website": "https://dakai.ro",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "depends": [
        "construction_site_closing",
        "industry_fsm_sale",
    ],
    "data": [
        "views/construction_site_closing_views.xml",
    ],
    "installable": True,
    "application": False,
}
