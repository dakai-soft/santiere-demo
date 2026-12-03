# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Legătura cost → linia de refacturare, pentru facturile refacturate dinainte."""


def migrate(cr, version):
    cr.execute("""
        UPDATE account_move_line aml
           SET site_reinvoice_line_id = link.so_line,
               site_reinvoice_qty = aml.quantity
          FROM (SELECT DISTINCT ON (aal.move_line_id) aal.move_line_id, aal.so_line
                  FROM account_analytic_line aal
                  JOIN sale_order_line sol ON sol.id = aal.so_line
                  JOIN account_move_line src ON src.id = aal.move_line_id
                 WHERE sol.is_expense
                   -- cantitatea se reține în unitatea liniei de vânzare; altfel, fără legătură
                   AND src.product_uom_id = sol.product_uom_id
                 ORDER BY aal.move_line_id, aal.id) link
         WHERE link.move_line_id = aml.id
    """)
