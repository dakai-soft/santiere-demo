# -*- coding: utf-8 -*-
{
'name':'Construction Site l10n RO Stock',
'description': "Construction Site l10n RO Stock",
'version': "19.0.0.0.1",
'category': "Construction",
'website': "https://dakai.ro",
'author': "Dakai SOFT SRL",
'maintainers': ["adrian-dks"],
'license': "OPL-1",
'installable': True,
  'data': [
    'views/project_view.xml',
    # 'views/project_category_views.xml',
    ],
  'depends': [
      'construction_site',
      'l10n_ro_stock',
      'l10n_ro_stock_account',
    ],
}
