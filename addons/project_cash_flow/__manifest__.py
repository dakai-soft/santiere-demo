# -*- coding: utf-8 -*-
{
    'name': 'Project Cash Flow Expert',
    'version': '19.0.1.2.0',
    'summary': """
        Project cash flow tracking: Planned vs Invoiced vs Paid.
    """,
    'description': """
        Advanced project Cash Flow management module:
        - Revenue planning based on Milestones (Sales Order).
        - Detailed expense planning per Task (OCA Style).
        - Actuals automatically computed from Customer/Vendor Invoices and Settlements.
        - Integration with the Timesheets system for labor costs.
        - Daily reporting through a SQL View (Pivot, Graph, List).
        - Every report row points to its document (budget line, milestone,
          invoice, bill, timesheet) and can be opened from the report.
        - Actuals carry a real category (labor, materials, equipment,
          subcontractors, other), from the invoice line: mapped from the
          product category or the account, correctable by hand.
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
        'security/project_cash_flow_rules.xml',
        'data/ir_cron_data.xml',
        'views/project_cashflow_views.xml',
        'views/project_task_views.xml',
        'views/project_project_views.xml',
        'views/project_milestone_views.xml',
        'views/account_views.xml',
        'report/cash_flow_report_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'project_cash_flow/static/src/scss/milestone_list.scss',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
