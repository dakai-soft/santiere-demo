# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    'name': 'Construction site subcontracting plan import',
    'summary': "Plan subcontracting from the outline import file",
    'description': "Construction site subcontracting plan import",
    'version': '19.0.1.1.0',
    'category': "Construction",
    'website': 'https://dakai.ro',
    'author': 'Dakai SOFT SRL',
    'maintainers': ["adrian-dks"],
    'license': 'OPL-1',
    'installable': True,
    'auto_install': True,
    'data': [],
    'depends': [
        'construction_site_product_import',
        'construction_site_subcontracting',
    ],
}
