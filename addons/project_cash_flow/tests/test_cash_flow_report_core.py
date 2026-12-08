# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestCashFlowReportCore(AccountTestInvoicingCommon):
    """Nucleul raportului: semnul după document, proiectul unic al liniei,
    plătitul la data plății, compania și măsurile pentru extensii."""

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
        cls.project = cls.env['project.project'].create({'name': 'Șantier nucleu'})
        cls.distribution = {str(cls.project.account_id.id): 100.0}

    def _post(self, move_type, amount, distribution=None, date='2026-03-10'):
        return self._create_invoice(
            move_type=move_type, invoice_date=date,
            invoice_line_ids=[self._prepare_invoice_line(
                price_unit=amount, product_id=self.product_a, tax_ids=[Command.clear()],
                analytic_distribution=distribution or self.distribution)],
            post=True)

    def _rows(self, project=None, **domain):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env['project.cash.flow.report'].search(
            [('project_id', '=', (project or self.project).id)]
            + [(field, '=', value) for field, value in domain.items()])

    def test_01_planned_sign_comes_from_type(self):
        Line = self.env['project.cashflow.budget.line']
        income = Line.create({'name': 'Avans client', 'project_id': self.project.id,
                              'date': '2026-04-01', 'type': 'income', 'amount': 5000.0})
        expense = Line.create({'name': 'Materiale', 'project_id': self.project.id,
                               'date': '2026-04-01', 'type': 'expense', 'amount': 1200.0})
        self.assertEqual(self._rows(budget_line_id=income.id).planned, 5000.0)
        self.assertEqual(self._rows(budget_line_id=expense.id).planned, -1200.0)
        # Pe pivot, coloana Planned dă soldul planificat: încasări − plăți.
        self.assertEqual(sum(self._rows(document_type='budget_line').mapped('planned')), 3800.0)

    def test_02_flow_type_comes_from_the_document(self):
        invoice = self._post('out_invoice', 800.0)
        refund = self._post('out_refund', 100.0)
        bill = self._post('in_invoice', 300.0)
        self.assertRecordValues(self._rows(move_id=invoice.id), [{'flow_type': 'in', 'invoiced': 800.0}])
        # Nota de credit către client: încasare negativă, nu plată.
        self.assertRecordValues(self._rows(move_id=refund.id), [{'flow_type': 'in', 'invoiced': -100.0}])
        self.assertRecordValues(self._rows(move_id=bill.id), [{'flow_type': 'out', 'invoiced': -300.0}])

    def test_03_shared_analytic_account_is_not_duplicated(self):
        twin = self.env['project.project'].create({
            'name': 'Șantier geamăn', 'account_id': self.project.account_id.id})
        bill = self._post('in_invoice', 700.0)
        rows = self.env['project.cash.flow.report'].search([('move_id', '=', bill.id)])
        self.assertFalse(rows, "Contul e comun: fără proiect pe linie, nu se atribuie niciunuia")
        employee = self.env['hr.employee'].sudo().create({'name': 'Montator', 'hourly_cost': 50.0})
        timesheet = self.env['account.analytic.line'].create({
            'name': 'Montaj', 'project_id': twin.id, 'unit_amount': 2.0, 'date': '2026-03-12',
            'employee_id': employee.id})
        rows = self._rows(project=twin, analytic_line_id=timesheet.id)
        self.assertEqual(len(rows), 1, "Pontajul are proiect: merge doar la el")
        self.assertFalse(self._rows(analytic_line_id=timesheet.id))

    def test_04_paid_on_the_payment_date(self):
        invoice = self._post('out_invoice', 1000.0)
        self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoice.ids,
        ).create({'amount': 400.0, 'payment_date': '2026-04-15'})._create_payments()
        invoice_row = self._rows(move_id=invoice.id)
        self.assertRecordValues(invoice_row, [{'invoiced': 1000.0, 'paid': 0.0}])
        payment = self._rows(document_type='payment')
        self.assertEqual(len(payment), 1)
        self.assertRecordValues(payment, [{
            'paid': 400.0, 'invoiced': 0.0, 'flow_type': 'in', 'analytic_line_id': invoice_row.analytic_line_id.id}])
        self.assertEqual(str(payment.date), '2026-04-15')

    def test_05_other_company_sees_nothing(self):
        self._post('out_invoice', 500.0)
        other = self.env['res.company'].create({'name': 'Altă firmă cash-flow'})
        user = self.env['res.users'].create({
            'name': 'Utilizator altă firmă', 'login': 'cashflow.other',
            'company_id': other.id, 'company_ids': [Command.set(other.ids)],
            'group_ids': [Command.set(self.env.ref('project.group_project_manager').ids)]})
        self.assertTrue(self._rows())
        rows = self.env['project.cash.flow.report'].with_user(user).with_company(other).search(
            [('project_id', '=', self.project.id)])
        self.assertFalse(rows)

    def test_06_timesheet_cost_only_for_its_user_or_approver(self):
        employee = self.env['hr.employee'].sudo().create({'name': 'Electrician', 'hourly_cost': 60.0})
        self.env['account.analytic.line'].create({
            'name': 'Pontaj', 'project_id': self.project.id, 'unit_amount': 3.0,
            'date': '2026-03-12', 'employee_id': employee.id})
        user = self.env['res.users'].create({
            'name': 'Utilizator proiect', 'login': 'cashflow.project.user',
            'group_ids': [Command.set(self.env.ref('project.group_project_user').ids)]})
        self.assertTrue(self._rows(document_type='timesheet'))
        rows = self.env['project.cash.flow.report'].with_user(user).search(
            [('project_id', '=', self.project.id), ('document_type', '=', 'timesheet')])
        self.assertFalse(rows, "Costul pontajului altcuiva nu se vede")

    def test_07_extension_measures_exist_and_are_zero(self):
        self._post('out_invoice', 250.0)
        rows = self._rows()
        self.assertTrue(rows)
        self.assertEqual(set(rows.mapped('forecast')) | set(rows.mapped('cash')), {0.0})
        self.assertEqual(rows.company_id, self.env.company)

    def test_08_budget_line_shows_without_flush(self):
        """`_depends`: totalul planificat vede linia salvată în aceeași tranzacție."""
        self.env['project.cashflow.budget.line'].create({
            'name': 'Încasare etapa 1', 'project_id': self.project.id,
            'date': '2026-05-01', 'type': 'income', 'amount': 2500.0})
        self.project.invalidate_recordset(['total_planned_revenue'])
        self.assertEqual(self.project.total_planned_revenue, 2500.0)

    def test_09_credit_note_reconciliation_is_not_money(self):
        """Ce e bani: doar plățile și extrasele. O notă de credit reconciliată cu
        factura nu e încasare."""
        invoice = self._post('out_invoice', 1000.0)
        refund = self._post('out_refund', 300.0)
        (invoice.line_ids | refund.line_ids).filtered(
            lambda line: line.account_id.account_type == 'asset_receivable').reconcile()
        self.assertFalse(self._rows(document_type='payment'), "Compensarea cu nota de credit nu e plată")
        self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoice.ids,
        ).create({'amount': 700.0, 'payment_date': '2026-05-02'})._create_payments()
        payment = self._rows(document_type='payment')
        self.assertEqual(payment.mapped('paid'), [700.0])
        self.assertEqual(str(payment.date), '2026-05-02')
        # Helper-ul pe document dă aceeași sumă, în moneda documentului.
        Move = self.env['account.move']
        self.env.flush_all()
        self.env.cr.execute(f"SELECT {Move._paid_by_payments_sql('am')} FROM account_move am WHERE am.id = %s",
                            [invoice.id])
        self.assertEqual(self.env.cr.fetchone()[0], 700.0)

    def test_10_project_paid_totals(self):
        invoice = self._post('out_invoice', 1000.0)
        bill = self._post('in_invoice', 400.0)
        for move, amount in ((invoice, 600.0), (bill, 400.0)):
            self.env['account.payment.register'].with_context(
                active_model='account.move', active_ids=move.ids,
            ).create({'amount': amount, 'payment_date': '2026-04-20'})._create_payments()
        self.env.flush_all()
        self.project.invalidate_recordset(['total_paid_revenue', 'total_paid_expense'])
        self.assertEqual(self.project.total_paid_revenue, 600.0)
        self.assertEqual(self.project.total_paid_expense, 400.0)
