# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command, fields
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestCashFlowCurrency(AccountTestInvoicingCommon):
    """Company in RON; 1 EUR = 5 RON from 2026-01-01, 4 RON from 2026-03-01."""

    @classmethod
    def setup_independent_company(cls, **kwargs):
        return super().setup_independent_company(
            currency_id=cls._enable_currency('RON').id, **kwargs)

    @classmethod
    def get_default_groups(cls):
        return (
            super().get_default_groups()
            | cls.quick_ref('project.group_project_manager')
            | cls.quick_ref('sales_team.group_sale_manager')
            | cls.quick_ref('analytic.group_analytic_accounting')
        )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ron = cls.setup_other_currency('RON', rates=[('2000-01-01', 1.0)])
        cls.eur = cls.setup_other_currency('EUR', rates=[
            ('2026-01-01', 0.2),
            ('2026-03-01', 0.25),
        ])
        cls.project_eur, cls.project_ron = cls.env['project.project'].create([
            {'name': 'EUR project'},
            {'name': 'RON project'},
        ])
        # Scris după creare: cu construction_site, moneda e calculată (readonly)
        # din comanda proiectului și valoarea dată la creare se ignoră.
        cls.project_eur.currency_id = cls.eur

    def _post_invoice(self, move_type, currency, amount, invoice_date, date=None,
                      distribution=None, **invoice_args):
        return self._create_invoice(
            move_type=move_type,
            currency_id=currency,
            invoice_date=invoice_date,
            date=date,
            invoice_line_ids=[self._prepare_invoice_line(
                price_unit=amount,
                tax_ids=[Command.clear()],
                analytic_distribution=distribution,
            )],
            post=True,
            **invoice_args,
        )

    @staticmethod
    def _distribution(*shares):
        return {str(project.account_id.id): percent for project, percent in shares}

    def _report(self, project, flow_type, measure='invoiced'):
        self.env.flush_all()
        lines = self.env['project.cash.flow.report'].search([
            ('project_id', '=', project.id),
            ('flow_type', '=', flow_type),
        ])
        return sum(lines.mapped(measure))

    def _assert_invoiced(self, project, revenue=0.0, expense=0.0):
        project.action_refresh_invoiced_amounts()
        self.assertAlmostEqual(project.invoiced_revenue, revenue, places=2)
        self.assertAlmostEqual(project.invoiced_expense, expense, places=2)
        self.assertAlmostEqual(self._report(project, 'in'), revenue, places=2)
        self.assertAlmostEqual(self._report(project, 'out'), expense, places=2)

    def test_setup(self):
        self.assertEqual(self.env.company.currency_id, self.ron)
        self.assertEqual(self.project_eur.currency_id, self.eur)
        self.assertEqual(self.project_ron.currency_id, self.ron)
        self.assertTrue(self.project_eur.account_id)
        self.assertTrue(self.project_ron.account_id)

    def test_eur_project_eur_invoice_exact_amount(self):
        """Invoice rate 5 (invoice date), accounting date at rate 4:
        the document amount is kept, not re-derived from the booked RON."""
        invoice = self._post_invoice(
            'out_invoice', self.eur, 1000.0, '2026-02-20', date='2026-03-05',
            distribution=self._distribution((self.project_eur, 100)))
        analytic_line = invoice.invoice_line_ids.analytic_line_ids
        self.assertEqual(analytic_line.date, fields.Date.to_date('2026-03-05'))
        self.assertAlmostEqual(analytic_line.amount, 5000.0)
        # Re-converting 5000 RON at 2026-03-05 would give 1250 EUR.
        self._assert_invoiced(self.project_eur, revenue=1000.0)

    def test_eur_invoice_split_distribution(self):
        """The analytic share is kept: 40% to EUR project, 60% to RON project."""
        self._post_invoice(
            'out_invoice', self.eur, 1000.0, '2026-02-20', date='2026-03-05',
            distribution=self._distribution((self.project_eur, 40), (self.project_ron, 60)))
        self._assert_invoiced(self.project_eur, revenue=400.0)
        self._assert_invoiced(self.project_ron, revenue=3000.0)

    def test_eur_project_ron_invoice_converted_at_line_date(self):
        self._post_invoice(
            'out_invoice', self.ron, 4000.0, '2026-03-10',
            distribution=self._distribution((self.project_eur, 100)))
        self._assert_invoiced(self.project_eur, revenue=1000.0)

    def test_eur_project_ron_invoice_rate_precedence(self):
        """Same rate lookup in Python and SQL, with global rates on
        2025-12-01 (0.1) and 2026-03-20 (0.5) next to the company ones."""
        self.env['res.currency.rate'].create([{
            'currency_id': self.eur.id,
            'name': date,
            'rate': rate,
            'company_id': False,
        } for date, rate in (('2025-12-01', 0.1), ('2026-03-20', 0.5))])
        for amount, date in ((1000.0, '2025-11-01'), (4000.0, '2025-12-15'), (2000.0, '2026-03-25')):
            self._post_invoice(
                'out_invoice', self.ron, amount, date,
                distribution=self._distribution((self.project_eur, 100)))
        # 1000 * 0.2 (no rate yet: earliest company rate before earliest global)
        # + 4000 * 0.1 (no company rate yet: global rate)
        # + 2000 * 0.25 (company rate beats the newer global rate)
        self._assert_invoiced(self.project_eur, revenue=1100.0)

    def test_branch_company_uses_root_rates(self):
        """Rates live on the root company only; a branch invoice uses them."""
        branch = self.env['res.company'].create({
            'name': 'RON branch',
            'parent_id': self.env.company.id,
        })
        self.cr.precommit.run()  # branch accounting setup
        invoice = self._post_invoice(
            'out_invoice', self.ron, 4000.0, '2026-03-10', company_id=branch.id,
            distribution=self._distribution((self.project_eur, 100)))
        self.assertEqual(invoice.invoice_line_ids.analytic_line_ids.company_id, branch)
        self._assert_invoiced(self.project_eur, revenue=1000.0)

    def test_company_currency_without_rates(self):
        """No RON rate at all: its rate defaults to 1.0."""
        self.ron.rate_ids.unlink()
        self._post_invoice(
            'out_invoice', self.ron, 4000.0, '2026-03-10',
            distribution=self._distribution((self.project_eur, 100)))
        self._assert_invoiced(self.project_eur, revenue=1000.0)

    def test_ron_project_eur_invoice(self):
        self._post_invoice(
            'out_invoice', self.eur, 1000.0, '2026-02-01',
            distribution=self._distribution((self.project_ron, 100)))
        self._assert_invoiced(self.project_ron, revenue=5000.0)

    def test_ron_project_ron_invoice(self):
        self._post_invoice(
            'out_invoice', self.ron, 3000.0, '2026-02-01',
            distribution=self._distribution((self.project_ron, 100)))
        self._assert_invoiced(self.project_ron, revenue=3000.0)

    def test_eur_project_eur_vendor_bill(self):
        bill = self._post_invoice(
            'in_invoice', self.eur, 500.0, '2026-01-15',
            distribution=self._distribution((self.project_eur, 100)))
        self.assertAlmostEqual(bill.invoice_line_ids.analytic_line_ids.amount, -2500.0)
        self._assert_invoiced(self.project_eur, expense=-500.0)

    def _ron_sale_line(self):
        order = self._create_sale_order_one_line(
            price_unit=10000.0,
            product_id=self.product_a,
            confirm=False,
            date_order='2026-02-10 10:00:00',
            validity_date='2026-07-31',
        )
        self.assertEqual(order.currency_id, self.ron)
        return order.order_line

    def test_milestone_income_converted_at_order_date(self):
        """10000 RON ordered on 2026-02-10 (rate 5) is 2000 EUR, even if
        the rate changed afterwards."""
        sale_line = self._ron_sale_line()
        milestone = self.env['project.milestone'].create({
            'name': 'Handover',
            'project_id': self.project_eur.id,
            'deadline': '2026-06-30',
            'sale_line_id': sale_line.id,
        })
        budget_line = milestone.budget_line_ids
        self.assertEqual(budget_line.type, 'income')
        self.assertEqual(budget_line.date, fields.Date.to_date('2026-06-30'))
        self.assertEqual(budget_line.currency_id, self.eur)
        self.assertAlmostEqual(budget_line.amount, 2000.0)
        self.assertAlmostEqual(self._report(self.project_eur, 'in', 'planned'), 2000.0)

    def test_milestone_income_quantity_percentage(self):
        """One sale line split over two milestones: each plans its share."""
        sale_line = self._ron_sale_line()
        milestones = self.env['project.milestone'].create([{
            'name': f'{percent:.0%}',
            'project_id': self.project_eur.id,
            'deadline': '2026-06-30',
            'sale_line_id': sale_line.id,
            'quantity_percentage': percent,
        } for percent in (0.3, 0.7)])
        first, second = (m.budget_line_ids.amount for m in milestones)
        self.assertAlmostEqual(first, 600.0)
        self.assertAlmostEqual(second, 1400.0)
        self.assertAlmostEqual(self._report(self.project_eur, 'in', 'planned'), 2000.0)

    def test_milestone_batch_create(self):
        sale_line = self._ron_sale_line()
        milestones = self.env['project.milestone'].create([
            {
                'name': 'EUR milestone',
                'project_id': self.project_eur.id,
                'deadline': '2026-06-30',
                'sale_line_id': sale_line.id,
            },
            {
                'name': 'RON milestone',
                'project_id': self.project_ron.id,
                'sale_line_id': sale_line.id,
            },
        ])
        eur_line, ron_line = (m.budget_line_ids for m in milestones)
        self.assertAlmostEqual(eur_line.amount, 2000.0)
        self.assertEqual(eur_line.project_id, self.project_eur)
        self.assertAlmostEqual(ron_line.amount, 10000.0)
        self.assertEqual(ron_line.project_id, self.project_ron)
        # Without a deadline the line is planned on the quotation validity date.
        self.assertEqual(ron_line.date, fields.Date.to_date('2026-07-31'))

    def test_milestone_without_date(self):
        milestone = self.env['project.milestone'].create({
            'name': 'Undated',
            'project_id': self.project_eur.id,
        })
        self.assertFalse(milestone.budget_line_ids)
        self.assertEqual(milestone._get_cashflow_amount(), 0.0)
