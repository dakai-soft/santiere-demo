# Copyright (C) 2026 Dakai Soft SRL
"""Semnarea unui contract de achiziție cere drept de achiziție.

`set_signed` nu verifica nimic în afară de `signed_date`, iar ACL-ul dădea
`base.group_user` write pe `smart.contract` — deci orice utilizator intern putea
semna. Pe un contract de achiziție semnarea nu e o simplă schimbare de stare:
`purchase_contract/models/smart_contract.py` creează contractele de facturare și
apelează `purchase.button_confirm()`. Adică un utilizator fără niciun drept de
achiziție ajungea să confirme comenzi de achiziție — escaladare de privilegii.
"""

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPoartaSemnare(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partener = cls.env['res.partner'].create({'name': 'Partener Semnare Test'})
        grup_user = cls.env.ref('base.group_user')
        cls.solicitant = cls.env['res.users'].create({
            'name': 'Solicitant Fara Achizitii', 'login': 'solicitant_semnare_test',
            'group_ids': [(6, 0, [grup_user.id])],
        })
        cls.achizitor = cls.env['res.users'].create({
            'name': 'Achizitor Simplu', 'login': 'achizitor_semnare_test',
            'group_ids': [(6, 0, [
                grup_user.id, cls.env.ref('purchase.group_purchase_user').id])],
        })
        cls.achizitor_manager = cls.env['res.users'].create({
            'name': 'Achizitor Manager', 'login': 'achizitor_mgr_semnare_test',
            'group_ids': [(6, 0, [
                grup_user.id, cls.env.ref('purchase.group_purchase_manager').id])],
        })

    def _contract(self, contract_type='purchase'):
        # `nr_document` completat: `set_signed` sare peste `setNumber()`, care ar
        # cere un regulament de numerotare configurat.
        return self.env['smart.contract'].create({
            'partner_id': self.partener.id,
            'contract_type': contract_type,
            'nr_document': 'TEST-SEMNARE-1',
            'signed_date': fields.Date.context_today(self.env.user),
        })

    # ------------------------------------------------------------------
    def test_01_managerul_de_achizitii_semneaza(self):
        """Cel căruia îi revine dreptul îl are din instalare."""
        self.assertTrue(
            self.achizitor_manager.has_group(
                'smart_contract.group_smart_contract_signer'),
            "managerul de achiziții trebuie să primească grupul de semnare")

        contract = self._contract()
        contract.with_user(self.achizitor_manager).set_signed()

        self.assertEqual(contract.status, 'semnat')

    def test_02_solicitantul_nu_poate_semna_achizitie(self):
        """Gaura raportată: un utilizator intern oarecare semna o achiziție."""
        contract = self._contract()

        with self.assertRaises(UserError) as eroare:
            contract.with_user(self.solicitant).set_signed()
        self.assertIn('Semnatar Contracte', str(eroare.exception))
        self.assertNotEqual(contract.status, 'semnat',
                            "contractul nu trebuie să rămână semnat")

    def test_03_achizitorul_simplu_nu_e_semnatar(self):
        """Dreptul e al managerului, nu al oricui lucrează în achiziții."""
        contract = self._contract()

        with self.assertRaises(UserError):
            contract.with_user(self.achizitor).set_signed()

    def test_04_poarta_nu_atinge_vanzarea(self):
        """Poarta e deocamdată doar pe achiziție, prin decizie.

        Pe vânzare semnătura urmează alt flux; restrângerea ei fără să știm
        cine semnează acolo ar rupe procesul existent. Deci un agent de
        vânzări semnează în continuare, fără să fie „Semnatar Contracte".
        """
        vanzator = self.env['res.users'].create({
            'name': 'Agent Vanzari Semnare', 'login': 'vanzator_semnare_test',
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('sales_team.group_sale_salesman').id])],
        })
        self.assertFalse(
            vanzator.has_group('smart_contract.group_smart_contract_signer'))
        # `smart_contract_own_salesman` (regulă preexistentă) limitează
        # vânzătorul la contractele proprii, deci contractul e al lui.
        contract = self._contract(contract_type='sale')
        contract.user_id = vanzator

        contract.with_user(vanzator).set_signed()   # poarta nu se aplică

        self.assertEqual(contract.status, 'semnat')

    def test_04b_pe_vanzare_opreste_ACL_ul_nu_poarta(self):
        """Ce se schimbă totuși pe vânzare: cine nu e nici vânzător, nici
        achizitor, nu mai are scriere pe `smart.contract`, deci nu mai poate
        semna - refuzat de ACL, nu de poartă.

        E consecința restrângerii cerute, nu a porții. Fixat aici ca să fie
        văzută, nu descoperită în producție.
        """
        contract = self._contract(contract_type='sale')

        with self.assertRaises(AccessError):
            contract.with_user(self.solicitant).set_signed()

    def test_05_utilizatorul_oarecare_nu_mai_are_scriere(self):
        """ACL: `base.group_user` a rămas doar cu citire pe `smart.contract`.

        Crearea și pregătirea rămân largi - le poate face cine cumpără sau cine
        vinde - dar nu orice utilizator intern.
        """
        contract = self._contract()

        self.assertTrue(contract.with_user(self.solicitant).has_access('read'))
        self.assertFalse(contract.with_user(self.solicitant).has_access('write'))
        self.assertTrue(contract.with_user(self.achizitor).has_access('write'),
                        "achizitorul pregătește contractul, chiar dacă nu-l semnează")
        self.assertTrue(contract.with_user(self.achizitor).has_access('create'))
