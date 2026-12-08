# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class CashFlowCommon(AccountTestInvoicingCommon):
    """Company in RON; 1 EUR = 5 RON from 2026-01-01, 4 RON from 2026-03-01.

    A EUR project and a RON project, each with its analytic account; the
    test sale order is 10000 RON, ordered on 2026-02-10, valid until 2026-07-31.
    """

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
        # Scris după creare: un modul care calculează moneda proiectului (ex.
        # din comanda lui) ignoră valoarea dată la creare și poate cere
        # contextul `allow_currency_update` pentru scrierea directă.
        cls.project_eur.with_context(allow_currency_update=True).currency_id = cls.eur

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
        """The stored totals of the project and the report agree."""
        project.action_refresh_invoiced_amounts()
        self.assertAlmostEqual(project.invoiced_revenue, revenue, places=2)
        self.assertAlmostEqual(project.invoiced_expense, expense, places=2)
        self.assertAlmostEqual(self._report(project, 'in'), revenue, places=2)
        self.assertAlmostEqual(self._report(project, 'out'), expense, places=2)

    def _ron_sale_line(self, price_unit=10000.0, **values):
        order = self._create_sale_order_one_line(
            price_unit=price_unit,
            product_id=self.product_a,
            confirm=False,
            date_order='2026-02-10 10:00:00',
            validity_date='2026-07-31',
            **values,
        )
        self.assertEqual(order.currency_id, self.ron)
        return order.order_line
