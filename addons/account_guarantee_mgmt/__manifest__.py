# -*- coding: utf-8 -*-
{
    'name': 'Management Garanții (SMR & Imobiliare)',
    'version': '19.0.1.0.4',
    'category': 'Accounting/Accounting',
    'summary': 'Gestionare unitară a garanțiilor de bună execuție și depozitelor imobiliare',
    'description': """
Acest modul oferă un cadru generic pentru:
- Reținerea garanțiilor SMR prin linii de factură.
- Colectarea garanțiilor imobiliare prin plăți directe.
- Monitorizarea soldurilor în multivalută.
- Reevaluarea automată a soldurilor în RON.
- Stingerea garanțiilor cu facturi de reparații/penalități.
    """,
    'author': 'Dakai SOFT SRL',
    'website': 'http://www.dakai.ro',
    'depends': [
        'smart_contract',
        'account_accountant',
        'accountant',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        
        'data/sequences.xml',
        'data/guarantee_product.xml',
        
        'wizard/guarantee_reconciliation_views.xml',
        
        'views/account_guarantee_type_views.xml',
        'views/account_guarantee_views.xml',
        'views/account_payment_views.xml',
        'views/menus.xml',
        'views/account_view_line_form_inherit.xml',
        'views/account_move_line_view_inherit.xml',
        'views/account_reconcile_model_views.xml',
        
        'report/reports.xml',
        'report/guarantee_ledger_template.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'OPL-1',
}