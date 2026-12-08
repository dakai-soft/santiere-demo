from odoo import models, fields


class AccountGuaranteeType(models.Model):
    _name = 'account.guarantee.type'
    _description = 'Tip Garanție'

    name = fields.Char(string="Denumire", required=True, translate=True)
    code = fields.Char(string="Cod", help="Ex: SMR, IMOB, MENT")
    active = fields.Boolean(default=True)

    guarantee_direction = fields.Selection([
        ('inbound', 'Primită (de la Client)'),
        ('outbound', 'Depusă (la Furnizor)')
    ], string="Direcție", default='inbound', required=True)

    default_account_id = fields.Many2one(
        'account.account',
        string="Cont Contabil Implicit",
        help="Contul unde se vor reflecta sumele (ex: 4191 sau 2678)"
    )

    compensation_account_id = fields.Many2one(
        'account.account',
        string="Cont Contabil Despagubire",
        help="Contul unde se vor aduna sumele despagubite"
    )

    description = fields.Text(string="Descriere Detaliată")