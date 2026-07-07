# -*- coding: utf-8 -*-
{
    'name': 'Project Cash Flow Expert',
    'version': '19.0.1.0.1',
    'summary': """
        Urmărire flux de numerar pe proiecte: Planificat vs Facturat vs Plătit.
    """,
    'description': """
        Modul avansat pentru managementul Cash Flow-ului în proiecte:
        - Planificare venituri bazată pe Milestones (Sales Order).
        - Planificare cheltuieli detaliată pe Task-uri (OCA Style).
        - Realizat calculat automat din Facturi Client/Furnizor și Deconturi.
        - Integrare cu sistemul de pontaj (Timesheets) pentru costuri de personal.
        - Raportare zilnică prin SQL View (Pivot, Graph, List).
    """,
    'author': 'Dakai Soft SRL',
    'website': 'http://www.dakai.ro',
    'category': 'Project',
    'license': 'OPL-1',
    'depends': [
        'base',
        'project',
        'sale_project',
        'hr_timesheet', 
        'account',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_cron_data.xml',
        'views/project_cashflow_views.xml',
        'views/project_task_views.xml',
        'views/project_project_views.xml',
        'report/cash_flow_report_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}