# Copyright (C) 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models


class StockMove(models.Model):
    """Punte pentru l10n_ro_stock_account: Inventar/Utilizator validează
    ieșirile, ca în stock_account, care scrie valoarea și nota contabilă cu
    sudo. De șters după corectura din OCA/l10n-romania 19.0 (Readme/GHID_DEVELOPER.md).

    Rezultatul revine în mediul apelantului (``with_env``), nu în non-sudo:
    un apelant deja în sudo (de ex. FSM) continuă în sudo."""

    _inherit = "stock.move"

    def _split_for_fifo_assignment(self):
        # FIFO pe locație: valoarea stratului se fixează prin value_manual,
        # al cărui invers creează product.value (ACL Inventar/Administrator)
        return super(StockMove, self.sudo())._split_for_fifo_assignment().with_env(self.env)

    def _create_account_move_ro_extra(self):
        # dare în folosință / aviz de livrare: nota contabilă suplimentară,
        # ca _create_account_move din stock_account
        return super(StockMove, self.sudo())._create_account_move_ro_extra().with_env(self.env)
