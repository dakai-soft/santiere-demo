# -*- coding: utf-8 -*-
{
    'name': 'Construction site dynamic template renderer',
    'description': "",
    'version': '19.0.0.0.2',
    'author': 'Dakai SOFT',
    'data': [
        'security/ir.model.access.csv',
        'security/renderer_company_rules.xml',
        'views/document_template_parameter_view.xml',
        'views/document_template_view.xml',
        'views/project_views.xml',
        'wizard/document_render_wizard_views.xml',
    ],
    'installable': True,
    'depends': ['project', 'construction_site'],
    'external_dependencies': {
        'python' : ['python-docx', 'docxcompose', 'PyPDF2'],
    },
}
