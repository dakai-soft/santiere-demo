# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from psycopg2 import IntegrityError

from odoo import Command
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestCashFlowCoreModels(AccountTestInvoicingCommon):
    """Linia de buget (sumă pozitivă, proiect din sarcină), costul planificat
    al sarcinii, moneda proiectului și categoria de cash-flow a liniei contabile."""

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
        cls.task = cls.env['project.task'].create({'name': 'Pereți', 'project_id': cls.project.id})
        cls.rental_account = cls.company_data['default_account_expense'].copy({'code': '612099'})

    def _budget_line(self, **values):
        return self.env['project.cashflow.budget.line'].create({
            'name': 'Chirie schelă', 'date': '2026-04-30', 'category': 'equipment',
            'task_id': self.task.id, 'amount': 100.0, **values})

    # Linia de buget

    def test_negative_amount_refused(self):
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self._budget_line(amount=-100.0)
            self.env.flush_all()

    def test_line_from_task_gets_project_and_company(self):
        line = self._budget_line()
        self.assertRecordValues(line, [{
            'project_id': self.project.id,
            'company_id': self.project.company_id.id,
            'type': 'expense',
        }])
        other = self.env['project.project'].create({'name': 'Alt șantier'})
        self.task.project_id = other
        self.assertEqual(line.project_id, other)

    def test_total_planned_cost_follows_amount_and_type(self):
        expense = self._budget_line(amount=100.0)
        self._budget_line(amount=50.0, type='income')
        self.assertEqual(self.task.total_planned_cost, 100.0)
        expense.amount = 150.0
        self.assertEqual(self.task.total_planned_cost, 150.0)
        expense.type = 'income'
        self.assertEqual(self.task.total_planned_cost, 0.0)

    # Moneda proiectului

    def test_project_currency_kept(self):
        eur = self.setup_other_currency('EUR')
        self.project.currency_id = eur
        self.project.partner_id = self.partner_a
        plan, _other_plans = self.env['account.analytic.plan']._get_all_plans()
        self.project.account_id = self.env['account.analytic.account'].create({
            'name': 'Alt cont', 'plan_id': plan.id})
        # Ce face o schimbare de companie: compute-ul upstream rulează din nou.
        self.env.add_to_compute(self.project._fields['currency_id'], self.project)
        self.assertEqual(self.project.currency_id, eur)

    def test_project_currency_filled_when_empty(self):
        self.project.currency_id = False
        self.env.add_to_compute(self.project._fields['currency_id'], self.project)
        self.assertEqual(self.project.currency_id, self.env.company.currency_id)

    # Categoria de cash-flow a liniei contabile

    def _bill(self, *accounts):
        return self._create_invoice(
            move_type='in_invoice', invoice_date='2026-03-10',
            invoice_line_ids=[self._prepare_invoice_line(
                price_unit=100.0, product_id=self.product_a, tax_ids=[Command.clear()],
                account_id=account.id) for account in accounts],
            post=True)

    def test_manual_category_survives_mapping_recompute(self):
        manual, auto = self._bill(self.rental_account, self.rental_account).invoice_line_ids
        # Fără mapare, linia nu are categorie (raportul o arată la „Other”).
        self.assertEqual((manual + auto).mapped('cashflow_category'), [False, False])
        manual.cashflow_category = 'subcon'
        self.assertTrue(manual.cashflow_category_manual)
        self.assertFalse(auto.cashflow_category_manual)

        # Maparea nouă nu atinge istoricul până la recalculul explicit.
        self.rental_account.cashflow_category = 'equipment'
        self.assertFalse(auto.cashflow_category)
        self.rental_account.action_recompute_cashflow_category()
        self.assertEqual(auto.cashflow_category, 'equipment')
        self.assertEqual(manual.cashflow_category, 'subcon')

        # O linie manuală rămâne așa și la o modificare din depends.
        manual.account_id = self.company_data['default_account_expense']
        self.assertEqual(manual.cashflow_category, 'subcon')

    def test_product_category_recompute_includes_children(self):
        parent = self.env['product.category'].create({'name': 'Materiale'})
        self.product_a.categ_id = self.env['product.category'].create({
            'name': 'Gips-carton', 'parent_id': parent.id})
        line = self._bill(self.rental_account).invoice_line_ids
        parent.cashflow_category = 'material'
        self.assertFalse(line.cashflow_category)
        parent.action_recompute_cashflow_category()
        self.assertEqual(line.cashflow_category, 'material')

    def test_computed_value_written_back_is_not_manual(self):
        """Clientul web trimite și valoarea calculată: nu e o corecție."""
        line = self._bill(self.rental_account).invoice_line_ids
        self.rental_account.cashflow_category = 'equipment'
        line.account_id = self.company_data['default_account_expense']
        line.write({'account_id': self.rental_account.id, 'cashflow_category': 'equipment'})
        self.assertFalse(line.cashflow_category_manual)
        line.write({'cashflow_category': 'material'})
        self.assertTrue(line.cashflow_category_manual)
