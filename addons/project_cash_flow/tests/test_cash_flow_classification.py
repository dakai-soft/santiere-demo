# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command
from odoo.tests import tagged

from .common import CashFlowCommon


@tagged('post_install', '-at_install')
class TestCashFlowClassification(CashFlowCommon):
    """Actuals are classified by document, not by sign (RON project), in the
    report (`_flow_type_sql`) and in the stored totals of the project
    (`_analytic_flow_type`) alike."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.project_ron
        cls.distribution = cls._distribution((cls.project, 100))

    def _post(self, move_type, amount):
        return self._post_invoice(
            move_type, self.ron, amount, '2026-02-01', distribution=self.distribution)

    def _rows(self, move):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env['project.cash.flow.report'].search([
            ('project_id', '=', self.project.id),
            ('move_id', '=', move.id),
            ('invoiced', '!=', 0),
        ], order='invoiced desc')

    def test_down_payment_and_final_invoice(self):
        """Down payment 40, then the final invoice: 100 and the -40 deduction.
        By sign it would be revenue 140 and expense -40."""
        order = self._create_sale_order(order_line=[self._prepare_order_line(
            price_unit=100.0,
            product_id=self.product_a,
            tax_ids=[Command.clear()],
            analytic_distribution=self.distribution,
        )])
        down_payment = self._create_down_payment_invoice(order, 'fixed', 40.0, post=True)
        final = self._create_final_invoice(order, post=True)
        self.assertEqual(down_payment.amount_total, 40.0)
        self.assertEqual(final.amount_total, 60.0)
        self.assertEqual(
            sorted(final.invoice_line_ids.analytic_line_ids.mapped('amount')), [-40.0, 100.0])
        self.assertRecordValues(self._rows(final), [
            {'flow_type': 'in', 'invoiced': 100.0, 'document_type': 'customer_invoice'},
            {'flow_type': 'in', 'invoiced': -40.0, 'document_type': 'customer_invoice'},
        ])
        self._assert_invoiced(self.project, revenue=100.0)

    def test_customer_credit_note_reduces_revenue(self):
        self._post('out_invoice', 1000.0)
        refund = self._post('out_refund', 300.0)
        self.assertRecordValues(self._rows(refund), [
            {'flow_type': 'in', 'invoiced': -300.0, 'document_type': 'customer_refund'}])
        self._assert_invoiced(self.project, revenue=700.0)

    def test_vendor_bill_and_refund(self):
        """The vendor refund (+100 analytic) reduces the expense instead of
        being reported as revenue."""
        self._post('in_invoice', 500.0)
        refund = self._post('in_refund', 100.0)
        self.assertRecordValues(self._rows(refund), [
            {'flow_type': 'out', 'invoiced': 100.0, 'document_type': 'vendor_refund'}])
        self._assert_invoiced(self.project, expense=-400.0)

    def test_receipts(self):
        self._post('out_receipt', 80.0)
        self._post('in_receipt', 30.0)
        self._assert_invoiced(self.project, revenue=80.0, expense=-30.0)

    def _timesheet(self, hours):
        employee = self.env['hr.employee'].sudo().create({'name': 'Worker', 'hourly_cost': 50.0})
        return self.env['account.analytic.line'].sudo().create({
            'name': 'Formwork',
            'project_id': self.project.id,
            'employee_id': employee.id,
            'unit_amount': hours,
            'date': '2026-02-01',
        })

    def test_timesheet_is_expense(self):
        timesheet = self._timesheet(3.0)
        self.assertEqual(timesheet.amount, -150.0)
        self.assertFalse(timesheet.general_account_id)
        self._assert_invoiced(self.project, expense=-150.0)
        self.assertEqual(self._invoiced_by_category(), {'labor': -150.0})

    def test_category_from_the_document(self):
        """The flow type does not change the category (`_invoiced_category_sql`):
        a timesheet is labor, a vendor bill without a mapping is other."""
        self._timesheet(2.0)
        self._post('in_invoice', 500.0)
        self.assertEqual(self._invoiced_by_category(), {'labor': -100.0, 'other': -500.0})

    def _invoiced_by_category(self):
        self.env.flush_all()
        groups = self.env['project.cash.flow.report'].formatted_read_group(
            [('project_id', '=', self.project.id), ('invoiced', '!=', 0)],
            ['category'], ['invoiced:sum'])
        return {group['category']: group['invoiced:sum'] for group in groups}

    def test_entries_by_general_account_then_sign(self):
        """Journal entry: a credit on an expense account (+50 analytic) lowers
        the expense, a debit on an income account (-20 analytic) lowers the
        revenue. Manual lines without account: by sign (+30 in, -10 out).
        By sign it would be revenue 80 and expense -30."""
        entry = self.env['account.move'].create({
            'move_type': 'entry',
            'date': '2026-02-01',
            'journal_id': self.company_data['default_journal_misc'].id,
            'line_ids': [
                Command.create({
                    'account_id': self.company_data['default_account_expense'].id,
                    'credit': 50.0,
                    'analytic_distribution': self.distribution,
                }),
                Command.create({
                    'account_id': self.company_data['default_account_revenue'].id,
                    'debit': 20.0,
                    'analytic_distribution': self.distribution,
                }),
                Command.create({
                    'account_id': self.company_data['default_account_assets'].id,
                    'debit': 30.0,
                }),
            ],
        })
        entry.action_post()
        self.assertEqual(
            sorted(entry.line_ids.analytic_line_ids.mapped('amount')), [-20.0, 50.0])
        self.assertRecordValues(self._rows(entry), [
            {'flow_type': 'out', 'invoiced': 50.0, 'document_type': 'journal_entry'},
            {'flow_type': 'in', 'invoiced': -20.0, 'document_type': 'journal_entry'},
        ])
        self.env['account.analytic.line'].create([{
            'name': name,
            'account_id': self.project.account_id.id,
            'amount': amount,
            'date': '2026-02-01',
        } for name, amount in (('Manual income', 30.0), ('Manual cost', -10.0))])
        self._assert_invoiced(self.project, revenue=10.0, expense=40.0)

    def test_other_expense_account(self):
        """An entry on an *Other Expenses* account (`expense_other`) is an
        expense, like every account of the expense group."""
        other_expense = self.company_data['default_account_expense'].copy(
            {'code': '658099', 'account_type': 'expense_other'})
        entry = self.env['account.move'].create({
            'move_type': 'entry',
            'date': '2026-02-01',
            'journal_id': self.company_data['default_journal_misc'].id,
            'line_ids': [
                Command.create({
                    'account_id': other_expense.id,
                    'credit': 25.0,
                    'analytic_distribution': self.distribution,
                }),
                Command.create({
                    'account_id': self.company_data['default_account_assets'].id,
                    'debit': 25.0,
                }),
            ],
        })
        entry.action_post()
        self.assertRecordValues(self._rows(entry), [{'flow_type': 'out', 'invoiced': 25.0}])
        self._assert_invoiced(self.project, expense=25.0)
