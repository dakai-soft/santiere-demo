# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command, fields
from odoo.tests import tagged

from odoo.addons.project_cash_flow.tests.common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestCashFlowCategorySubcontracting(CashFlowCategoryCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create({"name": "Masonry", "type": "service"})
        cls.partner = cls.env["res.partner"].create({"name": "Subcontractor"})
        cls.subcontracting = cls.env["project.task.subcontracting"].create({
            "task_id": cls.task.id,
            "product_id": cls.product.id,
            "planned_qty": 1.0,
            "planned_cost_unit": 300.0,
        })
        order = cls.env["purchase.order"].create({"partner_id": cls.partner.id})
        cls.order_line = cls.env["purchase.order.line"].create({
            "order_id": order.id,
            "product_id": cls.product.id,
            "product_qty": 1,
            "price_unit": 300.0,
        })
        cls.subcontracting.purchase_order_line_id = cls.order_line

    def _post_bill(self, distribution=None):
        self.env["account.move"].create({
            "move_type": "in_invoice",
            "partner_id": self.partner.id,
            "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({
                "product_id": self.product.id,
                "quantity": 1,
                "price_unit": 300.0,
                "tax_ids": [Command.clear()],
                "purchase_line_id": self.order_line.id,
                "analytic_distribution": distribution,
            })],
        }).action_post()
        # Costul efectiv (și linia analitică) se recalculează la flush.
        self.env.flush_all()

    def test_bill_without_distribution_books_effective_cost(self):
        """Fluxul din task: achiziția nu are distribuție analitică, costul
        ajunge pe proiect doar prin linia subcontractării."""
        self._post_bill()
        self.assertEqual(self.subcontracting.analytic_account_line_id.amount, -300.0)
        self.assertEqual(self._invoiced_by_category(), {"subcon": -300.0})

    def test_bill_on_project_is_not_counted_twice(self):
        self._post_bill({str(self.analytic_account.id): 100})
        self.assertEqual(self.subcontracting.analytic_account_line_id.amount, 0.0)
        self.assertEqual(self._invoiced_by_category(), {"subcon": -300.0})

    def test_bill_partly_on_project_books_the_rest(self):
        self._post_bill({str(self.analytic_account.id): 40})
        line = self.subcontracting.analytic_account_line_id
        self.assertAlmostEqual(line.amount, -180.0)
        self.assertAlmostEqual(line.unit_amount, 0.6)
        self.assertEqual(self._invoiced_by_category(), {"subcon": -300.0})

    def test_unlink_removes_analytic_line(self):
        self._post_bill()
        analytic_line = self.subcontracting.analytic_account_line_id
        self.subcontracting.unlink()
        self.assertFalse(analytic_line.exists())
        self.assertEqual(self._invoiced_by_category(), {})

    def test_line_from_task_form_is_not_a_timesheet(self):
        line = self.env["project.task.subcontracting"].with_context(
            default_project_id=self.project.id,
        ).create({
            "task_id": self.task.id,
            "product_id": self.product.id,
            "planned_qty": 1.0,
            "planned_cost_unit": 100.0,
        })
        self.assertFalse(line.analytic_account_line_id.project_id)
