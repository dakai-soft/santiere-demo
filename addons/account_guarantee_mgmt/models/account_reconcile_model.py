from odoo import fields, models
from odoo.exceptions import UserError


class AccountReconcileModel(models.Model):
    _inherit = 'account.reconcile.model'

    guarantee_type_id = fields.Many2one(
        'account.guarantee.type',
        string="Tip garanție",
        help="Completat: modelul e de garanție. La aplicare, contrapartida se "
             "leagă de garanția partenerului de acest tip, cu suma tranzacției; "
             "fără o astfel de garanție, reconcilierea e refuzată. Gol: modelul "
             "nu are legătură cu garanțiile.",
    )

    def _trigger_reconciliation_model(self, statement_line):
        """Doar un model de garanție caută și impune garanția; celelalte modele
        reconciliază ca în standard."""
        if not self.guarantee_type_id:
            return super()._trigger_reconciliation_model(statement_line)

        guarantee = self.env['account.guarantee'].search([
            ('partner_id', '=', statement_line.partner_id.id),
            ('type_id', '=', self.guarantee_type_id.id),
            ('total_retained', '=', abs(statement_line.amount)),
        ], limit=1) if statement_line.partner_id else self.env['account.guarantee']
        if not guarantee:
            raise UserError(self.env._(
                "Partenerul %(partner)s nu are o garanție de tip %(type)s cu suma "
                "%(amount)s: modelul „%(model)s” se aplică doar încasărilor de "
                "garanție.",
                partner=statement_line.partner_id.display_name or '-',
                type=self.guarantee_type_id.display_name,
                amount=statement_line.currency_id.format(abs(statement_line.amount)),
                model=self.display_name,
            ))

        result = super()._trigger_reconciliation_model(statement_line)
        _liquidity_lines, _suspense_lines, other_lines = statement_line._seek_for_lines()
        account = self.guarantee_type_id.default_account_id
        lines = other_lines.filtered(lambda line: line.account_id == account) if account else other_lines
        (lines or other_lines).write({'guarantee_id': guarantee.id})
        return result
