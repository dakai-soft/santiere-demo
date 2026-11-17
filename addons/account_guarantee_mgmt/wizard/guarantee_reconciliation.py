from odoo import models, fields, api, _
from odoo.exceptions import UserError


class GuaranteeReconciliationWizard(models.TransientModel):
    _name = 'guarantee.reconciliation.wizard'
    _description = 'Wizard Stingere Garanție'

    guarantee_id = fields.Many2one('account.guarantee', string="Garanție", required=True)
    partner_id = fields.Many2one(related='guarantee_id.partner_id')

    invoice_id = fields.Many2one(
        'account.move',
        string="Factură de Stins (Reparație/Penalitate)",
        required=True,
        domain="[('partner_id', '=', partner_id), ('payment_state', '!=', 'paid'), ('move_type', 'in', ('out_invoice', 'in_invoice'))]"
    )

    amount_to_reconcile = fields.Monetary(string="Suma de compensat", required=True)
    currency_id = fields.Many2one(related='guarantee_id.currency_id')

    @api.onchange('invoice_id')
    def _onchange_invoice(self):
        if self.invoice_id:
            # Propune suma rămasă de plată din factură, dar nu mai mult de soldul garanției
            max_amount = min(self.invoice_id.amount_residual, self.guarantee_id.balance)
            self.amount_to_reconcile = max_amount

    def action_apply_reconciliation(self):
        self.ensure_one()
        if self.amount_to_reconcile > self.guarantee_id.balance:
            raise UserError("Suma depășește soldul disponibil al garanției!")

        guarantee_account = self.guarantee_id.type_id.default_account_id
        is_inbound = self.guarantee_id.type_id.guarantee_direction == 'inbound'

        # Contul facturii pe care se face stingerea (creanță/datorie)
        invoice_term_lines = self.invoice_id.line_ids.filtered(
            lambda l: l.display_type == 'payment_term')
        invoice_account = invoice_term_lines[:1].account_id

        # Creăm o notă contabilă de compensare
        # Debit cont garanție / Credit cont factură (sau invers pentru furnizori)
        move_vals = {
            'move_type': 'entry',
            'date': fields.Date.today(),
            'ref': f"Compensare Garanție {self.guarantee_id.name} cu {self.invoice_id.name}",
            'line_ids': [
                (0, 0, {
                    'name': f"Descărcare Garanție {self.guarantee_id.name}",
                    'account_id': guarantee_account.id,
                    'debit': self.amount_to_reconcile if is_inbound else 0.0,
                    'credit': 0.0 if is_inbound else self.amount_to_reconcile,
                    'guarantee_id': self.guarantee_id.id,
                }),
                (0, 0, {
                    'name': f"Stingere Factură {self.invoice_id.name}",
                    'account_id': invoice_account.id,
                    'debit': 0.0 if is_inbound else self.amount_to_reconcile,
                    'credit': self.amount_to_reconcile if is_inbound else 0.0,
                    'partner_id': self.partner_id.id,
                }),
            ]
        }
        new_move = self.env['account.move'].create(move_vals)
        new_move.action_post()

        # Reconcilierea efectivă pe contul facturii pentru a o marca drept plătită
        if invoice_account and invoice_account.reconcile:
            new_term_line = new_move.line_ids.filtered(
                lambda l: l.account_id == invoice_account)
            to_reconcile = (invoice_term_lines + new_term_line).filtered(
                lambda l: not l.reconciled)
            if len(to_reconcile) > 1:
                to_reconcile.reconcile()

        return {'type': 'ir.actions.act_window_close'}
