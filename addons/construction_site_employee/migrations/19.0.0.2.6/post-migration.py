# Pontajul păstrează legătura cu planificarea aleasă la creare (`task_employee_id`).
# Pontajele existente se leagă după regula veche (aceeași zi), ca orele efective
# de până acum să rămână; liniile pe departament se calculează acum din
# pontajele legate, deci se recalculează.
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE account_analytic_line aal
           SET task_employee_id = te.id
          FROM project_task_employee te
         WHERE te.task_id = aal.task_id
           AND te.employee_id = aal.employee_id
           AND te.planned_date = aal.date
           AND aal.task_employee_id IS NULL
    """)
    _logger.info("construction_site_employee: %s timesheets linked", cr.rowcount)
    env = api.Environment(cr, SUPERUSER_ID, {})
    lines = env["project.task.employee"].search([("hr_department_id", "!=", False)])
    env.add_to_compute(lines._fields["effective_hours"], lines)
    env.flush_all()
    _logger.info("construction_site_employee: %s department lines recomputed", len(lines))
