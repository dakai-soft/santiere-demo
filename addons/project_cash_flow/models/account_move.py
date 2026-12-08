# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import api, models


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.model
    def _paid_reconciled_sql(self, move, source):
        """SQL: suma reconcilierilor liniilor de scadență ale documentului `move`
        (alias SQL), în moneda documentului, cu înregistrările `cm` care îndeplinesc
        condiția `source`."""
        return f"""
            COALESCE((
                SELECT SUM(CASE WHEN apr.debit_move_id = tl.id
                                THEN apr.debit_amount_currency
                                ELSE apr.credit_amount_currency END)
                FROM account_move_line tl
                JOIN account_partial_reconcile apr
                    ON apr.debit_move_id = tl.id OR apr.credit_move_id = tl.id
                JOIN account_move_line cl
                    ON cl.id = CASE WHEN apr.debit_move_id = tl.id
                                    THEN apr.credit_move_id ELSE apr.debit_move_id END
                JOIN account_move cm ON cm.id = cl.move_id
                WHERE tl.move_id = {move}.id
                  AND tl.display_type = 'payment_term'
                  AND {source}
            ), 0.0)
        """

    @api.model
    def _paid_by_payments_sql(self, move):
        """SQL: cât s-a plătit / încasat din documentul `move` (alias SQL), în
        moneda documentului, prin plăți și extrase bancare.

        Se adună reconcilierile liniilor de scadență ale documentului cu
        înregistrările plăților (`origin_payment_id`) și ale liniilor de extras
        (`statement_line_id`). Compensările, notele de credit și diferențele de
        curs nu sunt bani: nu intră.

        Plățile fără înregistrare contabilă (metodă de plată fără cont de
        decontare), legate de un singur document, în aceeași monedă: cele
        `in_process` se adună; cele `paid` doar cu ce depășesc reconcilierile cu
        extrase. Odoo le trece în `paid` la orice reconciliere parțială de aceeași
        sumă pe document; aceiași bani pot fi extrasul, nu o plată cu
        înregistrare. Excepție: `account_accountant` creează din linia de extras o
        plată cu înregistrare pentru reducerea la plata anticipată cu diferență de
        curs; doar la plata integrală, acoperită de plafonarea la 100% din raport.
        """
        by_payments = self._paid_reconciled_sql(move, "cm.origin_payment_id IS NOT NULL")
        by_statements = self._paid_reconciled_sql(
            move, "cm.statement_line_id IS NOT NULL AND cm.origin_payment_id IS NULL")
        return f"""
            ({by_payments}
             + (SELECT COALESCE(SUM(pay.amount) FILTER (WHERE pay.state = 'in_process'), 0.0)
                       + GREATEST({by_statements},
                                  COALESCE(SUM(pay.amount) FILTER (WHERE pay.state = 'paid'), 0.0))
                FROM account_move__account_payment rel
                JOIN account_payment pay ON pay.id = rel.payment_id
                WHERE rel.invoice_id = {move}.id
                  AND pay.move_id IS NULL
                  AND pay.state IN ('in_process', 'paid')
                  AND pay.currency_id = {move}.currency_id
                  AND (SELECT COUNT(*) FROM account_move__account_payment other
                       WHERE other.payment_id = pay.id) = 1))
        """
