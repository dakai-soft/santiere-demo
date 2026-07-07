{
    'name': 'Construction Site CRM',
    'version': '19.0.0.0.0',
    'description': 'Modul care adauga 2 campuri noi in modulul CRM',
    'author': 'Dakai Soft SRL',
    'website': 'http://www.dakai.ro',
    'license': 'OPL-1',
    'installable': True,
    'application': False,
    'auto_install': False,
    'category': 'Sales/CRM',
    'depends': [
        'crm',
        'project_type'
    ],
    'data': [
        'views/crm_leads_inherit.xml',
    ]
}