# -*- coding: utf-8 -*-
# Copyright 2023 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
'name':'Construction Site Plan Import',
'summary': "Import tasks, sub-tasks and everything planned on them from one Excel sheet",
'description': """Construction Site Plan Import

Reads a one-sheet outline file that plans tasks, sub-tasks and, for each of
them, materials, manpower, equipment, subcontracting and transport.  The file
carries names only, so re-importing a revised plan updates what is already
there instead of needing external ids.  The previous flat, products-only
template keeps working on the same field.
""",
'version': "19.0.3.1.2",
'category': "Construction",
'website': "https://dakai.ro",
'author': "Dakai SOFT SRL",
'maintainers': ["adrian-dks"],
'license': "OPL-1",
'installable': True,
  'data': [
    "security/ir.model.access.csv",
    "security/product_import_company_rules.xml",
    'views/procurement.xml',
    'wizard/project_task_product_import.xml',
    'views/project_task_view.xml',
    'views/project_project_view.xml',
    ],
  'depends': [
      'construction_site',
      ],
  'external_dependencies': {
      # openpyxl reads .xlsx, xlrd only reads legacy .xls since its 2.0 release.
      'python': ['openpyxl', 'xlrd'],
      },
}
