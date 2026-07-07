# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, tagged

from odoo.addons.smart_contract.model.contract_contract import ParsePathError


SPAN = (
    '<span class="sc-var sc-var--{sens}" data-sens="{sens}" '
    'data-name="{name}" data-type="{vtype}">[{ph}]</span>'
)


def _span(sens, name, vtype='text', ph='x'):
    return SPAN.format(sens=sens, name=name, vtype=vtype, ph=ph)


@tagged('post_install', '-at_install')
class TestParser(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ICP = cls.env['ir.config_parameter'].sudo()
        # Deterministic parser config for the test session.
        cls.ICP.set_param('smart_contract.parser.max_depth', '10')
        cls.ICP.set_param('smart_contract.parser.method_allowlist', '')
        cls.ICP.set_param('smart_contract.parser.field_blocklist', '')

        cls.partner = cls.env['res.partner'].create({'name': 'Acme Test SRL'})
        cls.contract = cls.env['smart.contract'].create({
            'partner_id': cls.partner.id,
            'contract_type': 'sale',
            'type': 'custommer',
        })

    def _make_element(self, text):
        return self.env['smart.contract.element'].create({
            'name': 'El',
            'tip': 'articol',
            'text': text,
            'contract_rel_id': self.contract.id,
            'contract_id': self.contract.id,
        })

    # -- pull contract field ------------------------------------------
    def test_pull_contract_field(self):
        el = self._make_element('Hi ' + _span('pull', 'contract.partner_id.name'))
        out = el._parse()
        self.assertIn('Acme Test SRL', out)
        self.assertIn('sc-var--resolved', out)
        # data-* attrs stripped on resolved spans.
        self.assertNotIn('data-name', out)
        self.assertNotIn('data-sens', out)
        status = el._resolve_status()
        self.assertEqual(status['resolved'], 1)
        self.assertEqual(status['unresolved'], 0)

    # -- pull nested relation -----------------------------------------
    def test_pull_nested_relation(self):
        el = self._make_element(_span('pull', 'contract.partner_id.name'))
        value = el._resolve_var('pull', 'contract.partner_id.name', 'text')
        self.assertEqual(value, 'Acme Test SRL')

    # -- blocked env / _cr --------------------------------------------
    def test_blocked_env(self):
        el = self._make_element('')
        with self.assertRaises(ParsePathError):
            el._resolve_var('pull', 'contract.env', 'text')

    def test_blocked_cr(self):
        el = self._make_element('')
        with self.assertRaises(ParsePathError):
            el._resolve_var('pull', 'contract._cr', 'text')

    def test_blocked_via_parse_marks_unresolved(self):
        el = self._make_element(_span('pull', 'contract.env'))
        out = el._parse()
        self.assertIn('sc-var--unresolved', out)
        # Unresolved spans keep their data-* attrs.
        self.assertIn('data-name="contract.env"', out)
        status = el._resolve_status()
        self.assertEqual(status['unresolved'], 1)
        self.assertEqual(status['unresolved_vars'][0]['name'], 'contract.env')

    # -- add on contract is forbidden ---------------------------------
    def test_add_on_contract_forbidden(self):
        el = self._make_element('')
        with self.assertRaises(ParsePathError):
            el._resolve_var('add', 'contract.name', 'text')

    # -- methods: blocked then allowed --------------------------------
    def test_method_not_in_allowlist(self):
        el = self._make_element('')
        self.ICP.set_param('smart_contract.parser.method_allowlist', '')
        with self.assertRaises(ParsePathError):
            el._resolve_var('pull', 'contract.set_name()', 'text')

    def test_method_allowed_after_param(self):
        el = self._make_element('')
        self.ICP.set_param('smart_contract.parser.method_allowlist', 'set_name')
        # set_name returns None but must not raise (method is callable+allowed).
        try:
            el._resolve_var('pull', 'contract.set_name()', 'text')
        except ParsePathError:
            self.fail("Allowed method should not raise ParsePathError")

    # -- depth limit ---------------------------------------------------
    def test_depth_limit(self):
        el = self._make_element('')
        self.ICP.set_param('smart_contract.parser.max_depth', '2')
        with self.assertRaises(ParsePathError):
            el._resolve_var('pull', 'contract.a.b.c', 'text')
        self.ICP.set_param('smart_contract.parser.max_depth', '10')

    # -- field blocklist ----------------------------------------------
    def test_field_blocklist(self):
        el = self._make_element('')
        self.ICP.set_param('smart_contract.parser.field_blocklist', 'partner_id')
        with self.assertRaises(ParsePathError):
            el._resolve_var('pull', 'contract.partner_id.name', 'text')
        self.ICP.set_param('smart_contract.parser.field_blocklist', '')

    # -- KV pull: attrelation & localrelation -------------------------
    def test_kv_pull_attrelation(self):
        self.env['smart.contract.related.data'].create({
            'name': 'rent', 'type': 'text', 'text': '1200 RON',
            'contract_id': self.contract.id,
        })
        el = self._make_element('')
        value = el._resolve_var('pull', 'attrelation.rent', 'text')
        self.assertEqual(value, '1200 RON')

    def test_kv_pull_localrelation(self):
        el = self._make_element(_span('pull', 'localrelation.note'))
        self.env['smart.contract.related.data'].create({
            'name': 'note', 'type': 'text', 'text': 'local value',
            'element_id': el.id,
        })
        value = el._resolve_var('pull', 'localrelation.note', 'text')
        self.assertEqual(value, 'local value')

    def test_kv_missing_returns_none(self):
        el = self._make_element('')
        self.assertIsNone(el._resolve_var('pull', 'attrelation.does_not_exist', 'text'))

    # -- add placeholder creation -------------------------------------
    def test_sync_add_placeholders_attrelation(self):
        el = self._make_element(_span('add', 'attrelation.deposit', 'monetary', 'deposit'))
        before = self.contract.related_data_ids.filtered(lambda r: r.name == 'deposit')
        self.assertFalse(before)
        el._sync_add_placeholders()
        rec = self.contract.related_data_ids.filtered(lambda r: r.name == 'deposit')
        self.assertTrue(rec)
        self.assertEqual(rec.type, 'currency')
        # idempotent: a second sync must not duplicate.
        el._sync_add_placeholders()
        again = self.contract.related_data_ids.filtered(lambda r: r.name == 'deposit')
        self.assertEqual(len(again), 1)

    def test_sync_add_placeholders_localrelation(self):
        el = self._make_element(_span('add', 'localrelation.signer', 'text', 'signer'))
        el._sync_add_placeholders()
        rec = el.attribute_ids.filtered(lambda r: r.name == 'signer')
        self.assertTrue(rec)
        self.assertEqual(rec.type, 'text')

    # -- status counts -------------------------------------------------
    def test_status_counts(self):
        text = (_span('pull', 'contract.partner_id.name')
                + ' / ' + _span('pull', 'contract.env'))
        el = self._make_element(text)
        status = el._resolve_status()
        self.assertEqual(status['resolved'], 1)
        self.assertEqual(status['unresolved'], 1)
        self.assertEqual(status['total'], 2)

    def test_count_sc_var_spans(self):
        text = _span('pull', 'contract.name') + _span('add', 'attrelation.k')
        Element = self.env['smart.contract.element']
        self.assertEqual(Element._count_sc_var_spans(text), 2)
        self.assertEqual(Element._count_sc_var_spans('${old.style}'), 0)

    # -- resolved loses data-* / unresolved keeps them ----------------
    def test_resolved_vs_unresolved_attrs(self):
        el = self._make_element(
            _span('pull', 'contract.partner_id.name')
            + _span('pull', 'contract._cr'))
        out = el._parse()
        self.assertIn('sc-var--resolved', out)
        self.assertIn('sc-var--unresolved', out)
        self.assertIn('data-name="contract._cr"', out)
        # The resolved span must not carry data-name="contract.partner_id.name".
        self.assertNotIn('data-name="contract.partner_id.name"', out)

    # -- contract-level reporting -------------------------------------
    def test_contract_unresolved_count_compute(self):
        el = self._make_element(_span('pull', 'contract.env'))
        el._parse()
        self.contract._compute_variable_status()
        self.assertGreaterEqual(self.contract.variable_unresolved_count, 1)
        action = self.contract.action_show_unresolved_variables()
        self.assertEqual(action['res_model'], 'smart.contract.element')
        self.assertIn(el.id, action['domain'][0][2])
