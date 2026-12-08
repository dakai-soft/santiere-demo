# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestCashFlowDocument(AccountTestInvoicingCommon):
    """Fiecare rând al raportului își arată documentul, iar realizatul își ia
    categoria de pe linia facturii: produs, apoi cont, apoi corecția manuală."""

    @classmethod
    def get_default_groups(cls):
        return (
            super().get_default_groups()
            | cls.quick_ref('project.group_project_manager')
            | cls.quick_ref('analytic.group_analytic_accounting')
        )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env['project.project'].create({'name': 'Șantier'})
        cls.distribution = {str(cls.project.account_id.id): 100.0}
        cls.rental_account = cls.company_data['default_account_expense'].copy({'code': '612099'})

    def _post(self, move_type, amount=1000.0, account=None):
        extra = {'account_id': account.id} if account else {}
        return self._create_invoice(
            move_type=move_type, invoice_date='2026-03-10',
            invoice_line_ids=[self._prepare_invoice_line(
                price_unit=amount, product_id=self.product_a, tax_ids=[Command.clear()],
                analytic_distribution=self.distribution, **extra)],
            post=True)

    def _rows(self, **domain):
        self.env.flush_all()
        # Raportul e un view SQL: o citire anterioară rămâne în cache.
        self.env.invalidate_all()
        return self.env['project.cash.flow.report'].search(
            [('project_id', '=', self.project.id)]
            + [(field, '=', value) for field, value in domain.items()])

    def test_vendor_bill_row_points_to_its_document(self):
        bill = self._post('in_invoice', 500.0)
        row = self._rows(move_id=bill.id)
        self.assertRecordValues(row, [{
            'document_type': 'vendor_bill', 'document': bill.name,
            'partner_id': bill.partner_id.id, 'flow_type': 'out',
            'category': 'other', 'invoiced': -500.0,
        }])
        action = row.action_open_document()
        self.assertEqual((action['res_model'], action['res_id']), ('account.move', bill.id))

    def test_customer_documents(self):
        invoice = self._post('out_invoice', 800.0)
        refund = self._post('out_refund', 100.0)
        self.assertEqual(self._rows(move_id=invoice.id).document_type, 'customer_invoice')
        # Nota de credit către client se judecă după document: încasare negativă.
        self.assertRecordValues(self._rows(move_id=refund.id), [{
            'document_type': 'customer_refund', 'flow_type': 'in', 'invoiced': -100.0}])

    def test_account_mapping_reaches_report(self):
        bill = self._post('in_invoice', 300.0, account=self.rental_account)
        self.assertEqual(self._rows(move_id=bill.id).category, 'other')
        # Maparea pusă după postare se aplică liniilor deja contabilizate
        # doar prin recalculul explicit de pe cont.
        self.rental_account.cashflow_category = 'equipment'
        self.assertFalse(bill.invoice_line_ids.cashflow_category)
        self.rental_account.action_recompute_cashflow_category()
        self.assertEqual(bill.invoice_line_ids.cashflow_category, 'equipment')
        self.assertEqual(self._rows(move_id=bill.id).category, 'equipment')

    def test_product_category_beats_account(self):
        parent = self.env['product.category'].create({
            'name': 'Materiale', 'cashflow_category': 'material'})
        child = self.env['product.category'].create({'name': 'Gips-carton', 'parent_id': parent.id})
        self.product_a.categ_id = child
        self.rental_account.cashflow_category = 'equipment'
        bill = self._post('in_invoice', 200.0, account=self.rental_account)
        self.assertEqual(self._rows(move_id=bill.id).category, 'material')

    def test_manual_correction(self):
        bill = self._post('in_invoice', 400.0)
        bill.invoice_line_ids.cashflow_category = 'subcon'
        self.assertEqual(self._rows(move_id=bill.id).category, 'subcon')

    def test_timesheet_and_planned_rows(self):
        employee = self.env['hr.employee'].sudo().create({'name': 'Montator', 'hourly_cost': 50.0})
        task = self.env['project.task'].create({'name': 'Pereți', 'project_id': self.project.id})
        timesheet = self.env['account.analytic.line'].create({
            'name': 'Montaj', 'project_id': self.project.id, 'task_id': task.id,
            'employee_id': employee.id, 'unit_amount': 2.0, 'date': '2026-03-12'})
        self.assertRecordValues(self._rows(analytic_line_id=timesheet.id), [{
            'document_type': 'timesheet', 'document': 'Montaj', 'category': 'labor',
            'employee_id': employee.id, 'task_id': task.id, 'move_id': False,
        }])
        budget_line = self.env['project.cashflow.budget.line'].create({
            'name': 'Chirie schelă', 'project_id': self.project.id, 'task_id': task.id,
            'date': '2026-04-30', 'category': 'equipment', 'type': 'expense', 'amount': 900.0})
        self.assertRecordValues(self._rows(budget_line_id=budget_line.id), [{
            'document_type': 'budget_line', 'document': 'Chirie schelă', 'planned': -900.0,
            'category': 'equipment', 'task_id': task.id,
        }])
        milestone = self.env['project.milestone'].create({
            'name': 'Recepție', 'project_id': self.project.id, 'deadline': '2026-06-30'})
        self.assertEqual(self._rows(milestone_id=milestone.id).document_type, 'milestone')
