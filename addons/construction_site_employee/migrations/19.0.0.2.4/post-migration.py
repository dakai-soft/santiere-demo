# Liniile de angajat create din pontaj, fără ore planificate, nu mai au linie
# de cash flow: se șterg cele existente, de 0. Legătura se rupe întâi, altfel
# ștergerea liniei de buget ar șterge în cascadă și linia de angajat.
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE project_task_employee te
           SET budget_line_id = NULL
          FROM project_cashflow_budget_line bl
         WHERE bl.id = te.budget_line_id
           AND COALESCE(bl.amount, 0) = 0
           AND COALESCE(te.planned_hours, 0) = 0
     RETURNING bl.id
    """)
    ids = tuple(row[0] for row in cr.fetchall())
    if ids:
        cr.execute("DELETE FROM project_cashflow_budget_line WHERE id IN %s", (ids,))
    _logger.info("construction_site_employee: %s budget lines of 0 removed", len(ids))
