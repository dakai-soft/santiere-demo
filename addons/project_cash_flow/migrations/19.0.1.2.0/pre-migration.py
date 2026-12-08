# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Înainte de constrângerile noi ale liniei de buget și de coloanele noi.

1. Suma planificată se stochează pozitivă, semnul îl dă `type`: sumele
   negative (din orice modul) devin pozitive, înainte de `CHECK(amount >= 0)`.
2. `type` devine obligatoriu: liniile fără tip sunt cheltuieli.
3. `project_id` se completează din sarcină, ca liniile din pagina sarcinii să
   ajungă în raport; `company_id` (related stocat) se umple aici, în SQL.
4. `cashflow_category_manual` pe liniile contabile: coloana se creează cu
   false, fără niciun recalcul al categoriei.
"""
import logging

from odoo.tools.sql import column_exists, create_column

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        UPDATE project_cashflow_budget_line SET amount = ABS(amount) WHERE amount < 0
    """)
    _logger.info("project_cash_flow: %d budget line(s) with a negative amount made positive",
                 cr.rowcount)
    cr.execute("UPDATE project_cashflow_budget_line SET type = 'expense' WHERE type IS NULL")
    _logger.info("project_cash_flow: %d budget line(s) without a type set to expense",
                 cr.rowcount)
    cr.execute("""
        UPDATE project_cashflow_budget_line bl
           SET project_id = t.project_id
          FROM project_task t
         WHERE bl.task_id = t.id
           AND t.project_id IS NOT NULL
           AND bl.project_id IS NULL
    """)
    _logger.info("project_cash_flow: %d budget line(s) given the project of their task",
                 cr.rowcount)

    if not column_exists(cr, 'project_cashflow_budget_line', 'company_id'):
        create_column(cr, 'project_cashflow_budget_line', 'company_id', 'int4')
        cr.execute("""
            UPDATE project_cashflow_budget_line bl
               SET company_id = p.company_id
              FROM project_project p
             WHERE bl.project_id = p.id
        """)

    if not column_exists(cr, 'account_move_line', 'cashflow_category_manual'):
        # Cu DEFAULT, PostgreSQL nu rescrie tabela; valoarea implicită se
        # scoate apoi, ca restul coloanelor gestionate de ORM.
        cr.execute("""
            ALTER TABLE account_move_line
            ADD COLUMN cashflow_category_manual boolean DEFAULT false
        """)
        cr.execute("""
            ALTER TABLE account_move_line ALTER COLUMN cashflow_category_manual DROP DEFAULT
        """)
