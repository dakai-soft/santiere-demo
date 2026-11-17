# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
# Liniile analitice create din formularul de task au preluat proiectul din
# context: hr_timesheet le-a tratat ca pontaje și le-a pus suma din costul
# orar al angajatului. Se scoate proiectul și se resincronizează suma.
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE account_analytic_line aal
           SET project_id = NULL, task_id = NULL
          FROM project_task_subcontracting x
         WHERE x.analytic_account_line_id = aal.id
           AND aal.project_id IS NOT NULL
     RETURNING x.id
    """)
    ids = [row[0] for row in cr.fetchall()]
    if not ids:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.invalidate_all()
    env["project.task.subcontracting"].browse(ids).syncAnalyticLines()
    env.flush_all()
    _logger.info("%s: %s linii analitice resincronizate", "project.task.subcontracting", len(ids))
