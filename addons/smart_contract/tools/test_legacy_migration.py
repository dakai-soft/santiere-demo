# -*- coding: utf-8 -*-
"""Pure-logic unit tests for ``legacy_migration.convert_legacy_text``.

These intentionally have NO Odoo dependency so they can be executed with a
plain Python interpreter:

    python3 -m unittest smart_contract.tools.test_legacy_migration -v
    # or
    python3 smart_contract/tools/test_legacy_migration.py
"""
import unittest

try:
    # When run as part of the package (python3 -m unittest ...).
    from .legacy_migration import convert_legacy_text, convert_legacy_expr
except ImportError:  # pragma: no cover - direct script execution fallback
    import os
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from legacy_migration import convert_legacy_text, convert_legacy_expr


class TestConvertLegacyText(unittest.TestCase):

    def test_contract_field(self):
        out, methods = convert_legacy_text('${contract.partner_id.name}')
        self.assertIn('sc-var sc-var--pull', out)
        self.assertIn('data-sens="pull"', out)
        self.assertIn('data-name="contract.partner_id.name"', out)
        self.assertIn('data-type="text"', out)
        self.assertIn('[contract.partner_id.name]', out)
        self.assertNotIn('${', out)
        self.assertEqual(methods, [])

    def test_contract_simple_field(self):
        out, methods = convert_legacy_text('${contract.name}')
        self.assertIn('data-name="contract.name"', out)
        self.assertIn('data-type="text"', out)
        self.assertEqual(methods, [])

    def test_contract_method(self):
        out, methods = convert_legacy_text('${contract.get_total()}')
        self.assertIn('sc-var sc-var--pull', out)
        self.assertIn('data-sens="pull"', out)
        self.assertIn('data-name="contract.get_total()"', out)
        self.assertIn('data-type="text"', out)
        self.assertEqual(methods, ['get_total'])

    def test_contract_nested_method(self):
        out, methods = convert_legacy_text('${contract.partner_id.some_method()}')
        self.assertIn('data-name="contract.partner_id.some_method()"', out)
        self.assertEqual(methods, ['some_method'])

    def test_attrelation_with_col(self):
        out, methods = convert_legacy_text('${attrelation.parking_spots.number_int}')
        self.assertIn('sc-var sc-var--pull', out)
        self.assertIn('data-name="attrelation.parking_spots"', out)
        self.assertIn('data-type="integer"', out)
        self.assertIn('[parking_spots]', out)
        self.assertEqual(methods, [])

    def test_attrelation_monetary_col(self):
        out, _m = convert_legacy_text('${attrelation.rent.number}')
        self.assertIn('data-name="attrelation.rent"', out)
        self.assertIn('data-type="monetary"', out)

    def test_attrelation_float_col(self):
        out, _m = convert_legacy_text('${attrelation.area.number_float}')
        self.assertIn('data-type="float"', out)

    def test_attrelation_datetime_col(self):
        out, _m = convert_legacy_text('${attrelation.signed.data}')
        self.assertIn('data-type="datetime"', out)

    def test_attrelation_date_col(self):
        out, _m = convert_legacy_text('${attrelation.signed.data_date}')
        self.assertIn('data-type="date"', out)

    def test_attrelation_unknown_col_defaults_text(self):
        out, _m = convert_legacy_text('${attrelation.foo.bar}')
        self.assertIn('data-type="text"', out)
        self.assertIn('data-name="attrelation.foo"', out)

    def test_attrelation_no_col_defaults_text(self):
        out, _m = convert_legacy_text('${attrelation.foo}')
        self.assertIn('data-type="text"', out)
        self.assertIn('data-name="attrelation.foo"', out)

    def test_localrelation_with_col(self):
        out, methods = convert_legacy_text('${localrelation.deposit.number}')
        self.assertIn('data-name="localrelation.deposit"', out)
        self.assertIn('data-type="monetary"', out)
        self.assertIn('[deposit]', out)
        self.assertEqual(methods, [])

    def test_mixed_text(self):
        src = 'Hello ${contract.name}, your rent is ${attrelation.rent.number} RON.'
        out, methods = convert_legacy_text(src)
        self.assertTrue(out.startswith('Hello '))
        self.assertIn('your rent is ', out)
        self.assertIn('RON.', out)
        self.assertIn('data-name="contract.name"', out)
        self.assertIn('data-name="attrelation.rent"', out)
        self.assertNotIn('${', out)
        self.assertEqual(methods, [])

    def test_multiple_methods_deduplicated(self):
        src = '${contract.a()} and ${contract.a()} and ${contract.b()}'
        out, methods = convert_legacy_text(src)
        self.assertEqual(methods, ['a', 'b'])

    def test_noop_unknown_namespace(self):
        src = '${unknown.thing}'
        out, methods = convert_legacy_text(src)
        self.assertEqual(out, src)
        self.assertEqual(methods, [])

    def test_noop_plain_text(self):
        src = 'No variables here at all.'
        out, methods = convert_legacy_text(src)
        self.assertEqual(out, src)
        self.assertEqual(methods, [])

    def test_noop_contract_bare(self):
        # ``${contract}`` has no path -> left unchanged.
        src = '${contract}'
        out, methods = convert_legacy_text(src)
        self.assertEqual(out, src)
        self.assertEqual(methods, [])

    def test_empty_and_none(self):
        self.assertEqual(convert_legacy_text(''), ('', []))
        self.assertEqual(convert_legacy_text(None), (None, []))

    def test_convert_expr_directly(self):
        span, method = convert_legacy_expr('contract.foo()')
        self.assertEqual(method, 'foo')
        self.assertIn('data-name="contract.foo()"', span)
        span2, method2 = convert_legacy_expr('garbage')
        self.assertIsNone(span2)
        self.assertIsNone(method2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
