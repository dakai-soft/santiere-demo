# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class AccountAnalyticLine(models.Model):
    _inherit = "account.analytic.line"

    def unlink(self):
        # O refacturare retrasă cât șantierul e deschis (ciornă, anulare, analitic schimbat) nu
        # se mai păstrează: altfel ar reveni după închidere, ca vânzare nouă.
        withdrawn = self.env["account.move.line"]
        for analytic_line in self.sudo().filtered(
            lambda line: line.so_line.is_expense and line.move_line_id.site_reinvoice_line_id == line.so_line
        ):
            move_line = analytic_line.move_line_id
            if not analytic_line.so_line.order_id._get_reinvoice_locked_sites(
                move_line.product_id, move_line.analytic_distribution
            ):
                withdrawn |= move_line
        withdrawn.write({"site_reinvoice_line_id": False, "site_reinvoice_qty": 0})
        return super().unlink()
