# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.fields import Command
from odoo.tests import tagged

from odoo.addons.sale.tests.common import TestSaleCommon


@tagged("post_install", "-at_install")
class TestPlannedRevenue(TestSaleCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.group_ids |= cls.quick_ref("project.group_project_manager")
        product = cls._create_product(
            name="Construction works", type="service", list_price=10000.0, service_tracking="no",
        )
        cls.order = cls.env["sale.order"].create({
            "partner_id": cls.partner_a.id,
            "order_line": [Command.create({"product_id": product.id, "tax_ids": [Command.clear()]})],
        })
        cls.order.action_confirm()
        cls.line = cls.order.order_line
        cls.project = cls.env["project.project"].create({"name": "Site", "partner_id": cls.partner_a.id})

    def _create_task(self, **values):
        return self.env["project.task"].create({
            "name": "Foundation", "project_id": self.project.id, "sale_line_id": self.line.id, **values,
        })

    def test_create_keeps_given_planned_revenue(self):
        self.assertEqual(self._create_task(planned_revenue=8000.0).planned_revenue, 8000.0)

    def test_create_without_planned_revenue_takes_sale_line(self):
        self.assertEqual(self._create_task().planned_revenue, self.line.price_subtotal)
