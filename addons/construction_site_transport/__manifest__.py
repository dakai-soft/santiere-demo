# -*- coding: utf-8 -*-
{
    'name': 'Construction site transport',
    'description': "",
    'version': '19.0.0.0.7',
    'author': 'Dakai SOFT',
    'website': 'https://dakai.ro',
    'maintainers': ["adrian-dks"],
    'license': 'OPL-1',
    'installable': True,
    'data': [
        'security/ir.model.access.csv',
        'security/transport_company_rules.xml',
        'reports/project_cost_structure.xml',
        'reports/report_transport.xml',
        'views/project_task_view.xml',
        'views/transport.xml',
        # 'data/demo_static_data.xml',
        # 'views/project_task_content.xml',
    ],
    'category': '',
    'depends': ['construction_site', 'fleet'],
}
