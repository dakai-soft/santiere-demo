from odoo.tests import common, tagged
from odoo import fields
from odoo.exceptions import UserError


@tagged('post_install', '-at_install', 'account_guarantee')
class TestGuaranteeFlow(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Setup Partener, Conturi și Jurnale
        cls.partner = cls.env['res.partner'].create({'name': 'Test Partener Imobiliar'})
        cls.company = cls.env.company
        cls.currency_eur = cls.env.ref('base.EUR')

        # Creare Tip Garanție
        cls.guarantee_type = cls.env['account.guarantee.type'].create({
            'name': 'Garanție Bună Execuție',
            'code': 'SMR',
            'guarantee_direction': 'inbound',
            # Odoo 19: `account.account` a trecut de la `company_id` la
            # `company_ids` (contul poate fi partajat intre companii), deci
            # filtrarea se face cu `in`, nu cu `=`.
            'default_account_id': cls.env['account.account'].search([
                ('account_type', '=', 'liability_current'),
                ('company_ids', 'in', cls.company.ids)
            ], limit=1).id
        })

    def test_01_smr_retention_flow(self):
        """ Testăm reținerea unei garanții dintr-o factură de client.

        Reținerea SMR pe o factură EMISĂ de noi este o CREANȚĂ: clientul reține
        1.000 din cei 10.000 facturați, deci banii ne rămân de primit (contul
        2678 dat ca exemplu în ajutorul câmpului `default_account_id`). Pe o
        factură client, linia cu `price_unit` negativ DEBITEAZĂ contul.

        Deci acest scenariu are nevoie de o garanție în care debitul CREȘTE
        soldul — direcția `outbound` în termenii modulului. Tipul din
        `setUpClass` e `inbound`, unde creditul crește soldul (așa îl folosesc
        wizardul de compensare, care eliberează debitând, și
        `test_03`, care reține creditând).

        NOTĂ pentru discuție: cele două etichete de direcție - „Primită (de la
        Client)" / „Depusă (la Furnizor)" - nu acoperă toate cazurile reale. Aici
        garanția e REȚINUTĂ DE CLIENT din factura noastră, adică nici primită de
        la client, nici depusă la furnizor, deși contabil se comportă ca a doua.
        E o chestiune de denumire, nu de calcul.
        """
        # 1. Creăm obiectul Garanție
        guarantee_type_receivable = self.env['account.guarantee.type'].create({
            'name': 'Garanție Bună Execuție (reținută de client)',
            'code': 'SMR-CR',
            'guarantee_direction': 'outbound',
            # NU `asset_receivable`: Odoo rezervă conturile de creanță/datorie
            # pentru latura de termen de plată a facturii, iar o linie de produs
            # pe un astfel de cont dezechilibrează nota
            # (`UserError: The entry is not balanced`). Contul 2678 „alte creanțe
            # imobilizate", dat ca exemplu în ajutorul câmpului, este
            # `asset_non_current`.
            'default_account_id': self.env['account.account'].search([
                ('account_type', 'in', ('asset_non_current', 'asset_fixed')),
                ('company_ids', 'in', self.company.ids)
            ], limit=1).id,
        })
        guarantee = self.env['account.guarantee'].create({
            'name': 'Garanție Bloc A1',
            'partner_id': self.partner.id,
            'type_id': guarantee_type_receivable.id,
            'currency_id': self.company.currency_id.id,
        })

        # 2. Creăm factura cu reținere (SMR)
        #
        # `guarantee_id` sta pe LINIE, nu pe antet: modelul il defineste pe
        # `account.move.line` (`models/account_move_line.py`), fiindca o factura
        # poate purta o reținere pentru o garantie si restul liniilor pentru
        # altceva. Pe antet ridica `ValueError: Invalid field 'guarantee_id' in
        # 'account.move'`.
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner.id,
            'invoice_line_ids': [
                (0, 0, {
                    'name': 'Servicii Construcții',
                    'quantity': 1,
                    'price_unit': 10000,
                }),
                (0, 0, {
                    'name': 'Reținere Garanție SMR',
                    'quantity': 1,
                    'price_unit': -1000,
                    'account_id': guarantee_type_receivable.default_account_id.id,
                    'guarantee_id': guarantee.id,
                })
            ]
        })
        invoice.action_post()

        # Verificăm dacă liniile de jurnal au preluat guarantee_id
        guarantee_lines = invoice.line_ids.filtered(lambda l: l.guarantee_id == guarantee)
        self.assertTrue(guarantee_lines, "Liniile contabile trebuie să fie legate de garanție")

        # Verificăm soldul calculat al garanției
        guarantee._compute_amounts()
        self.assertEqual(guarantee.balance, 1000.0, "Soldul garanției trebuie să fie 1000")

    def test_02_payment_guarantee_flow(self):
        """ Testăm încasarea unei garanții prin Account Payment (Model Imobiliar) """
        guarantee = self.env['account.guarantee'].create({
            'name': 'Depozit Rezervare Ap 4',
            'partner_id': self.partner.id,
            'type_id': self.guarantee_type.id,
            'currency_id': self.currency_eur.id,
        })

        # Înregistrăm o plată în EUR
        payment = self.env['account.payment'].create({
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': self.partner.id,
            'amount': 500.0,
            'currency_id': self.currency_eur.id,
            'is_guarantee_payment': True,
            'guarantee_id': guarantee.id,
            'journal_id': self.env['account.journal'].search([('type', '=', 'bank')], limit=1).id,
        })
        payment.action_post()

        guarantee._compute_amounts()
        # Soldul urmeaza SETUP-UL tipului de garantie: contribuie doar liniile de
        # pe contul din tip. `is_guarantee_payment` propaga `guarantee_id` pe
        # liniile de BANCA si de CREANTA ale plății (vezi
        # `account_payment.action_post`), niciuna dintre ele nefiind contul
        # garantiei — deci tranzactia nu atinge contul implicat in garantii si
        # soldul rămâne zero. Asa e corect.
        #
        # Aici se vede si limita mecanismului: marcarea unei plati ca plata de
        # garantie NU muta banii pe contul garantiei, deci nu alimenteaza soldul.
        # Ca sa o faca, plata ar trebui sa posteze pe `default_account_id` al
        # tipului (sau sa genereze nota de transfer) — o decizie de flux, nu de
        # calcul, semnalata separat.
        self.assertEqual(
            guarantee.balance, 0.0,
            "O plata care nu atinge contul garantiei nu intra in sold")
        self.assertEqual(
            guarantee.total_retained, 0.0,
            "Nimic retinut: nicio linie pe contul garantiei")

    def test_03_wizard_reconciliation(self):
        """ Testăm descărcarea garanției printr-o factură de reparații folosind wizard-ul """
        # Setup inițial: Garanție de 1000 RON
        guarantee = self.env['account.guarantee'].create({
            'name': 'Garanție Mentenanță',
            'partner_id': self.partner.id,
            'type_id': self.guarantee_type.id,
        })

        # Simulăm o intrare manuală de credit (reținere)
        self.env['account.move'].create({
            'move_type': 'entry',
            'line_ids': [(0, 0, {
                'name': 'Garanție Inițială',
                'account_id': self.guarantee_type.default_account_id.id,
                'credit': 1000.0,
                'guarantee_id': guarantee.id,
            }), (0, 0, {
                'name': 'Counterpart',
                'account_id': self.partner.property_account_receivable_id.id,
                'debit': 1000.0,
            })]
        }).action_post()

        # Creăm o factură de reparații de 200 RON
        repair_inv = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner.id,
            'invoice_line_ids': [(0, 0, {
                'name': 'Reparații perete',
                'price_unit': 200.0,
            })]
        })
        repair_inv.action_post()

        # Rulăm Wizard-ul de compensare
        wizard = self.env['guarantee.reconciliation.wizard'].with_context(
            active_id=guarantee.id
        ).create({
            'guarantee_id': guarantee.id,
            'invoice_id': repair_inv.id,
            'amount_to_reconcile': 200.0,
        })
        wizard.action_apply_reconciliation()

        guarantee._compute_amounts()
        self.assertEqual(guarantee.balance, 800.0, "Soldul rămas trebuie să fie 800 după compensare")

@tagged('post_install', '-at_install', 'account_guarantee')
class TestGuaranteeBankReconcile(common.TransactionCase):
    """Reconcilierea bancară: doar un model de garanție (cu tip de garanție)
    caută și impune garanția."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env['res.partner'].create({'name': 'Chiriaș Reconciliere'})
        accounts = cls.env['account.account'].search([('company_ids', 'in', cls.company.ids)])
        cls.guarantee_account = accounts.filtered(lambda a: a.account_type == 'liability_current')[:1]
        cls.expense_account = accounts.filtered(lambda a: a.account_type == 'expense')[:1]
        cls.guarantee_type = cls.env['account.guarantee.type'].create({
            'name': 'Depozit chiriaș',
            'code': 'IMOB',
            'guarantee_direction': 'inbound',
            'default_account_id': cls.guarantee_account.id,
        })
        cls.bank_journal = cls.env['account.journal'].search([
            ('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)

    def _statement_line(self, amount):
        return self.env['account.bank.statement.line'].create({
            'journal_id': self.bank_journal.id,
            'partner_id': self.partner.id,
            'amount': amount,
            'payment_ref': 'Încasare test',
            'date': fields.Date.today(),
        })

    def _model(self, account, guarantee_type=False):
        return self.env['account.reconcile.model'].create({
            'name': f'Model {account.code}',
            'guarantee_type_id': guarantee_type and guarantee_type.id,
            'line_ids': [(0, 0, {
                'account_id': account.id,
                'amount_type': 'percentage',
                'amount_string': '100',
            })],
        })

    def _guarantee(self, amount):
        guarantee = self.env['account.guarantee'].create({
            'name': 'Depozit S1',
            'partner_id': self.partner.id,
            'type_id': self.guarantee_type.id,
            'currency_id': self.company.currency_id.id,
        })
        move = self.env['account.move'].create({
            'move_type': 'entry',
            'partner_id': self.partner.id,
            'line_ids': [
                (0, 0, {'account_id': self.expense_account.id, 'partner_id': self.partner.id, 'debit': amount}),
                (0, 0, {'account_id': self.guarantee_account.id, 'partner_id': self.partner.id,
                        'credit': amount, 'guarantee_id': guarantee.id}),
            ],
        })
        move.action_post()
        guarantee._compute_amounts()
        return guarantee

    def test_ordinary_model_is_not_blocked(self):
        """Model obișnuit (comision, încasare), partener fără garanție: se
        reconciliază (înainte: „Nu ai garantie pentru acest partener…”)."""
        for amount in (-45.0, 300.0):
            st_line = self._statement_line(amount)
            self._model(self.expense_account)._trigger_reconciliation_model(st_line)
            _liquidity, suspense, other = st_line._seek_for_lines()
            self.assertFalse(suspense)
            self.assertEqual(other.account_id, self.expense_account)

    def test_guarantee_model_requires_guarantee(self):
        """Model de garanție, fără garanția partenerului cu această sumă:
        reconcilierea e refuzată, linia rămâne în suspensie."""
        st_line = self._statement_line(300.0)
        with self.assertRaises(UserError):
            self._model(self.guarantee_account, self.guarantee_type)._trigger_reconciliation_model(st_line)
        self.assertTrue(st_line._seek_for_lines()[1])

    def test_guarantee_model_links_guarantee(self):
        guarantee = self._guarantee(300.0)
        self.assertEqual(guarantee.total_retained, 300.0)
        st_line = self._statement_line(300.0)
        self._model(self.guarantee_account, self.guarantee_type)._trigger_reconciliation_model(st_line)
        _liquidity, suspense, other = st_line._seek_for_lines()
        self.assertFalse(suspense)
        self.assertEqual(other.guarantee_id, guarantee)

    def test_guarantee_model_other_type_refused(self):
        """Garanția există, dar de alt tip decât al modelului: refuzat."""
        self._guarantee(300.0)
        other_type = self.env['account.guarantee.type'].create({
            'name': 'Bună execuție', 'code': 'SMR', 'guarantee_direction': 'inbound',
            'default_account_id': self.guarantee_account.id,
        })
        st_line = self._statement_line(300.0)
        with self.assertRaises(UserError):
            self._model(self.guarantee_account, other_type)._trigger_reconciliation_model(st_line)
