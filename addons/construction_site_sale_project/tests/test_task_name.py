# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.fields import Command
from odoo.tests import new_test_user, tagged

from odoo.addons.sale.tests.common import SaleCommon


@tagged("post_install", "-at_install")
class TestTaskName(SaleCommon):
    """Numele sarcinii generate la confirmare nu depinde de limba utilizatorului."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("ro_RO")
        cls.user_en = new_test_user(
            cls.env, "sale_project_en", lang="en_US",
            groups="sales_team.group_sale_manager,project.group_project_manager",
        )
        cls.task_product = cls._create_product(
            name="General Product", type="service", service_tracking="task_in_project",
        )
        cls.task_product.with_context(lang="ro_RO").name = "Produs general"
        cls.customer_ro, cls.customer_en = cls.env["res.partner"].create([
            {"name": "Client RO", "lang": "ro_RO"},
            {"name": "Client EN", "lang": "en_US"},
        ])

    def _confirm(self, customer, *description):
        """Comandă confirmată de utilizatorul englez; descrierea se adaugă
        după denumirea produsului calculată în limba clientului."""
        order = self.env["sale.order"].with_user(self.user_en).create({
            "partner_id": customer.id,
            "order_line": [Command.create({"product_id": self.task_product.id, "price_unit": 1000.0})],
        })
        line = order.order_line
        line.name = "\n".join((line.name, *description))
        order.action_confirm()
        return line

    def test_customer_language_differs_from_user(self):
        line = self._confirm(self.customer_ro, "Tencuieli interioare")
        self.assertEqual(line.name, "Produs general\nTencuieli interioare")
        self.assertEqual(line.task_id.name, "Tencuieli interioare")
        self.assertFalse(line.task_id.description)
        self.assertEqual(line.task_id.planned_revenue, line.price_subtotal)

    def test_same_language(self):
        line = self._confirm(self.customer_en, "Interior plastering")
        self.assertEqual(line.task_id.name, "Interior plastering")

    def test_multiline_description_in_customer_language(self):
        line = self._confirm(self.customer_ro, "Tencuieli", "Zugrăveli")
        self.assertEqual(line.task_id.name, "Produs general")
        self.assertEqual(line.task_id.description, "<p>Tencuieli<br>Zugrăveli</p>")
