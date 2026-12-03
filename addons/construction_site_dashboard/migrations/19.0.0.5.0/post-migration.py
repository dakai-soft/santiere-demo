# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""A single section in Dashboards: the dashboards of the old sections
(Execution, Finance, Resources, Warranty) move to "Construction Site" before
Odoo deletes the old sections (the group is required on a dashboard)."""


def migrate(cr, version):
    cr.execute("""
        UPDATE spreadsheet_dashboard d
           SET dashboard_group_id = main.res_id
          FROM ir_model_data old, ir_model_data main
         WHERE old.module = 'construction_site_dashboard'
           AND old.model = 'spreadsheet.dashboard.group'
           AND old.name LIKE 'spreadsheet_dashboard_group_construction\\_%%'
           AND d.dashboard_group_id = old.res_id
           AND main.module = 'construction_site_dashboard'
           AND main.name = 'spreadsheet_dashboard_group_construction'
    """)
