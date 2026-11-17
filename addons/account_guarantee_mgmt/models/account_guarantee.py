from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

class AccountGuarantee(models.Model):
    _name = 'account.guarantee'
    _description = 'Management Garanții'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string="Referință",
        required=True,
        copy=False,
        default=lambda self: 'Nou',
        tracking=True
    )
    partner_id = fields.Many2one(
        'res.partner',
        string="Partener",
        required=True,
        tracking=True
    )
    type_id = fields.Many2one(
        'account.guarantee.type',
        string="Tip Garanție"
    )
    analytic_account_id = fields.Many2one(
        'account.analytic.account',
        string="Contract/Proiect"
    )
    contract_id = fields.Many2one(
        'smart.contract',
        string="Contract")
    selected_data_id = fields.Many2one(
        comodel_name='smart.contract.related.data',
        string="Date Selectate",
    )
    currency_id = fields.Many2one(
        'res.currency',
        string="Valută Garanție",
        required=True,
        default=lambda self: self.env.company.currency_id
    )
    company_id = fields.Many2one(
        'res.company',
        default=lambda self: self.env.company
    )

    # Sume calculate din contabilitate
    total_retained = fields.Monetary(
        string="Total Reținut/Încasat",
        compute="_compute_amounts",
        currency_field='currency_id',
        store=True,
    )
    total_released = fields.Monetary(
        string="Total Restituit",
        compute="_compute_amounts",
        currency_field='currency_id',
        store=True,
    )
    total_deducted = fields.Monetary(
        string="Total Penaliăți/Reparații",
        compute="_compute_amounts",
        currency_field='currency_id',
        store=True,
    )
    balance = fields.Monetary(
        string="Sold Curent",
        compute="_compute_amounts",
        currency_field='currency_id',
        store=True
    )

    balance_company_curr = fields.Monetary(
        string="Sold (RON)",
        compute="_compute_amounts",
        currency_field='company_currency_id',
        store=True,
    )
    company_currency_id = fields.Many2one(
        related='company_id.currency_id',
        string="Monedă Companie"
    )

    state = fields.Selection([
        ('draft', 'Ciornă'),
        ('active', 'Activă'),
        ('closed', 'Închisă'),
        ('forfeited', 'Confiscată')
    ], string="Status", default='draft', tracking=True)

    expiration_date = fields.Date(string="Dată Expirare", tracking=True)

    move_line_ids = fields.One2many(
        'account.move.line',
        'guarantee_id',
        string="Linii Contabile"
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nou') == 'Nou':
                vals['name'] = self.env['ir.sequence'].next_by_code('account.guarantee') or 'Nou'
        return super().create(vals_list)

    @api.depends(
        'move_line_ids',
        'move_line_ids.amount_currency',
        'move_line_ids.balance',
        'move_line_ids.parent_state',
        # Contul liniei si moneda decid ce intra in sold, deci trebuie sa
        # declanseze recalcularea.
        'move_line_ids.account_id',
        'move_line_ids.currency_id',
        'currency_id',
        # Setup-ul tipului de garantie: contul, contul de despagubire si
        # direcția (care da semnul).
        'type_id',
        'type_id.default_account_id',
        'type_id.compensation_account_id',
        'type_id.guarantee_direction',
    )
    def _compute_amounts(self):
        for rec in self:
            move_lines = rec.move_line_ids.filtered(lambda l: l.parent_state == 'posted')

            if not rec.type_id:
                # Fără tip de garanție nu putem calcula soldurile; evităm să blocăm
                # recompute-ul în masă cu o eroare.
                rec.total_retained = 0.0
                rec.total_released = 0.0
                rec.total_deducted = 0.0
                rec.balance = 0.0
                rec.balance_company_curr = 0.0
                continue

            # CE INTRA IN SOLD: contul din setup-ul tipului de garantie, nu tipul
            # documentului. O retinere poate ajunge pe o factura, pe un storno
            # sau pe o nota manuala; ce decide apartenenta e contul.
            #
            # Varianta anterioara filtra pe
            #   move_type in ('in_invoice', 'out_invoice', 'in_refund', 'out_refund')
            # deci ignora tocmai cele doua cai pe care modulul le implementeaza
            # explicit:
            #   * nota de compensare a wizardului, care e `move_type='entry'` -
            #     propria lui nota era invizibila pentru soldul pe care il
            #     verifica, deci compensarea nu putea functiona niciodata;
            #   * intrarile manuale pe contul garantiei.
            # O plata (`account.payment`) rămâne pe drept in afara soldului:
            # `is_guarantee_payment` propaga `guarantee_id` pe liniile de banca
            # si de creanta, care NU sunt contul garantiei - deci tranzactia nu
            # atinge contul implicat in garantii si nu contribuie.
            account = rec.type_id.default_account_id
            compensation_account = rec.type_id.compensation_account_id

            # SEMNUL vine din direcția garantiei, nu din tipul documentului.
            # Pentru o garantie PRIMITA de la client, contul e o datorie: o
            # retinere il CREDITEAZA (`balance` negativ in convenția Odoo), iar
            # restituirea il debiteaza. Pentru una DEPUSA la furnizor, contul e o
            # creanta si totul e in oglinda.
            sign = -1 if rec.type_id.guarantee_direction == 'inbound' else 1

            def contribution(line):
                """Suma cu care linia crește (+) sau scade (-) garanția."""
                if line.currency_id == rec.currency_id:
                    # `amount_currency` e 0 pe o nota in moneda companiei.
                    amount = line.amount_currency or line.balance
                else:
                    # Fallback: moneda companiei. Exact doar cand garantia e in
                    # moneda companiei; altfel cifra e informativa.
                    amount = line.balance
                return sign * amount

            on_account = move_lines.filtered(lambda l: l.account_id == account)
            moves = [contribution(line) for line in on_account]

            rec.total_retained = sum(m for m in moves if m > 0)
            rec.total_released = -sum(m for m in moves if m < 0)
            rec.total_deducted = sum(
                -contribution(line) for line in move_lines.filtered(
                    lambda l: compensation_account and l.account_id == compensation_account
                )
            )
            rec.balance = sum(moves)
            rec.balance_company_curr = sign * sum(on_account.mapped('balance'))

    def action_activate(self):
        return self.update({'state': 'active'})

    def action_close(self):
        return self.update({'state': 'closed'})

    def action_forfeit(self):
        return self.write({'state': 'forfeited'})

    def action_view_ledger_lines(self):
        return True
