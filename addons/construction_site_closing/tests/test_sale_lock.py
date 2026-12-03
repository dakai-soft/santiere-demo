# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSiteSalesLock(TransactionCase):
    """Nicio vânzare pe un șantier închis, arhivat sau în garanție."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Site Client"})
        cls.category = cls.env["project.category"].create({
            "name": "Sales Lock Category",
            "project_sequence_id": cls.env["ir.sequence"].create({"name": "Sales Lock Seq"}).id,
        })
        # planul proiectelor: refacturarea găsește comanda după contul proiectului
        cls.plan = next(cls.env["account.analytic.plan"]._get_all_plans())
        cls.site = cls._site("Site in warranty")
        cls.other_site = cls._site("Open site")
        cls.service = cls.env["product.product"].create({
            "name": "Site Work", "type": "service", "list_price": 100,
        })
        cls.warranty = cls.env.ref("construction_site_closing.project_stage_warranty")

    @classmethod
    def _site(cls, name):
        return cls.env["project.project"].create({
            "name": name,
            "is_construction_site": True,
            "category_id": cls.category.id,
            "partner_id": cls.partner.id,
            "allow_billable": True,
            "account_id": cls.env["account.analytic.account"].create({
                "name": f"{name} Analytic", "plan_id": cls.plan.id,
            }).id,
        })

    def _order(self, project=None, analytic=None, product=None):
        line = {"product_id": (product or self.service).id, "product_uom_qty": 1}
        if analytic:
            line["analytic_distribution"] = {str(analytic.id): 100}
        return self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "project_id": project.id if project else False,
            "order_line": [(0, 0, line)],
        })

    def _put_in_warranty(self, site=None):
        (site or self.site).stage_id = self.warranty

    # ------------------------------------------------------------------
    # Ce blochează
    # ------------------------------------------------------------------

    def test_01_open_site_sells(self):
        order = self._order(self.site, self.site.account_id)
        order.action_confirm()
        self.assertEqual(order.state, "sale")
        self.assertFalse(self.site.site_sales_locked)

    def test_02_warranty_stage_locks(self):
        self._put_in_warranty()
        self.assertTrue(self.site.site_sales_locked)
        with self.assertRaises(ValidationError):
            self._order(self.site)

    def test_03_analytic_line_locks(self):
        self._put_in_warranty()
        with self.assertRaises(ValidationError):
            self._order(analytic=self.site.account_id)
        order = self._order()
        with self.assertRaises(ValidationError):
            order.order_line.analytic_distribution = {str(self.site.account_id.id): 100}

    def test_04_product_creating_tasks_in_the_site_locks(self):
        product = self.env["product.product"].create({
            "name": "Site Task Service", "type": "service",
            "service_tracking": "task_global_project", "project_id": self.site.id,
        })
        self._put_in_warranty()
        with self.assertRaises(ValidationError):
            self._order(product=product)

    def test_05_draft_before_closing_is_not_confirmed(self):
        order = self._order(self.site)
        self._put_in_warranty()
        with self.assertRaises(ValidationError):
            order.action_confirm()
        self.assertEqual(order.state, "draft")

    def test_06_closed_or_archived_site_locks(self):
        closing = self.env["construction.site.closing"].create({"project_id": self.site.id})
        closing.write({"state": "closed", "closing_type": "definitive"})
        self.assertTrue(self.site.site_sales_locked, "Închis (definitiv)")
        closing.write({"state": "new"})
        self.assertFalse(self.site.site_sales_locked, "Redeschis: vânzările revin")
        self.site.action_archive()
        self.assertTrue(self.site.site_sales_locked, "Arhivat")

    def test_07_other_projects_unaffected(self):
        self._put_in_warranty()
        order = self._order(self.other_site, self.other_site.account_id)
        order.action_confirm()
        self.assertEqual(order.state, "sale")

    def test_08_shared_analytic_account_does_not_lock(self):
        self.other_site.account_id = self.site.account_id
        self._put_in_warranty()
        order = self._order(analytic=self.site.account_id)
        order.action_confirm()
        self.assertEqual(order.state, "sale", "Contul e și al unui proiect deschis")

    def test_09_project_field_hides_locked_sites(self):
        self._put_in_warranty()
        domain = self.env["sale.order"]._fields["project_id"].domain
        self.assertIn("site_sales_locked", domain)
        visible = self.env["project.project"].search(
            Domain([("site_sales_locked", "=", False), ("id", "in", (self.site | self.other_site).ids)]))
        self.assertEqual(visible, self.other_site)

    def test_10_existing_orders_keep_invoicing(self):
        order = self._order(self.site, self.site.account_id)
        order.action_confirm()
        self._put_in_warranty()
        # avansul nu e o vânzare nouă
        self.env["sale.order.line"].create({
            "order_id": order.id, "product_id": self.service.id, "product_uom_qty": 1,
            "is_downpayment": True, "analytic_distribution": {str(self.site.account_id.id): 100},
        })
        for vals in ({}, {"is_expense": True}):
            with self.assertRaises(ValidationError):
                self.env["sale.order.line"].create({
                    "order_id": order.id, "product_id": self.service.id, "product_uom_qty": 1, **vals,
                })

    # ------------------------------------------------------------------
    # Refacturarea cheltuielilor
    # ------------------------------------------------------------------

    def _bill(self, product, site):
        bill = self.env["account.move"].create({
            "move_type": "in_invoice",
            "partner_id": self.partner.id,
            "invoice_date": "2026-11-01",
            "invoice_line_ids": [(0, 0, {
                "product_id": product.id, "quantity": 1, "price_unit": 50,
                "analytic_distribution": {str(site.account_id.id): 100},
            })],
        })
        bill.action_post()
        return bill

    def _cost_product(self):
        return self.env["product.product"].create({
            "name": "Site Cost", "type": "service", "standard_price": 50,
            "invoice_policy": "order", "expense_policy": "cost",
        })

    def test_11_expense_not_reinvoiced_on_locked_site(self):
        cost = self._cost_product()
        order = self._order(self.site)
        order.action_confirm()
        self._bill(cost, self.site)
        self.assertEqual(len(order.order_line.filtered("is_expense")), 1, "Șantier deschis: se refacturează")

        self._put_in_warranty()
        bill = self._bill(cost, self.site)
        self.assertEqual(bill.state, "posted", "Costul se înregistrează")
        self.assertEqual(len(order.order_line.filtered("is_expense")), 1, "Nicio vânzare nouă")
        self.assertFalse(bill.line_ids.analytic_line_ids.so_line)
        self.assertEqual(bill.line_ids.analytic_line_ids.account_id, self.site.account_id,
                         "Costul rămâne pe șantier")
        self.assertIn(order.name, bill.message_ids[:1].body)

    def test_12_open_site_bill_posts_despite_a_line_on_a_locked_site(self):
        # comanda șantierului deschis are și o linie pe contul șantierului intrat în garanție
        order = self._order(self.other_site)
        self.env["sale.order.line"].create({
            "order_id": order.id, "product_id": self.service.id, "product_uom_qty": 1,
            "analytic_distribution": {str(self.site.account_id.id): 100},
        })
        order.action_confirm()
        self._put_in_warranty()
        bill = self._bill(self._cost_product(), self.other_site)
        self.assertEqual(bill.state, "posted")
        self.assertEqual(len(order.order_line.filtered("is_expense")), 1, "Șantierul deschis se refacturează")

    def test_13_reposted_bill_keeps_its_reinvoice(self):
        order = self._order(self.site)
        order.action_confirm()
        bill = self._bill(self._cost_product(), self.site)
        expense = order.order_line.filtered("is_expense")
        self.assertEqual(expense.qty_delivered, 1)
        self._put_in_warranty()
        bill.button_draft()
        bill.action_post()
        self.assertEqual(order.order_line.filtered("is_expense"), expense, "Nicio linie nouă")
        self.assertEqual(expense.qty_delivered, 1, "Refacturarea de dinainte de garanție rămâne")
        self.assertFalse([body for body in bill.message_ids.mapped("body") if "re-invoiced" in (body or "")])
        self.assertEqual(bill.invoice_line_ids.site_reinvoice_line_id, expense)

    def test_14_new_bill_does_not_take_an_orphan_reinvoice(self):
        cost = self._cost_product()
        order = self._order(self.site)
        order.action_confirm()
        first = self._bill(cost, self.site)
        orphan = order.order_line.filtered("is_expense")
        first.button_draft()
        first.action_post()  # Odoo creează o linie nouă; cea veche rămâne fără cost
        current = order.order_line.filtered("is_expense") - orphan
        self.assertEqual((orphan.qty_delivered, current.qty_delivered), (0, 1))
        self._put_in_warranty()
        bill = self._bill(cost, self.site)
        self.assertEqual((orphan.qty_delivered, current.qty_delivered), (0, 1), "Nicio vânzare nouă")
        self.assertFalse(bill.invoice_line_ids.site_reinvoice_line_id)
        self.assertIn(order.name, bill.message_ids[:1].body)

    def test_15_more_quantity_after_lock_is_not_reinvoiced(self):
        order = self._order(self.site)
        order.action_confirm()
        bill = self._bill(self._cost_product(), self.site)
        expense = order.order_line.filtered("is_expense")
        self._put_in_warranty()
        bill.button_draft()
        bill.invoice_line_ids.quantity = 2
        bill.action_post()
        self.assertLessEqual(expense.qty_delivered, 1, "Cantitatea în plus nu se refacturează")
        self.assertIn(order.name, bill.message_ids[:1].body)

    def test_16_copied_reinvoice_line_is_not_confirmed(self):
        order = self._order(self.other_site)
        self.env["sale.order.line"].create({
            "order_id": order.id, "product_id": self._cost_product().id, "product_uom_qty": 1,
            "is_expense": True, "analytic_distribution": {str(self.site.account_id.id): 100},
        })
        self._put_in_warranty()
        with self.assertRaises(ValidationError):
            order.action_confirm()

    def test_17_other_unit_after_lock_is_not_reinvoiced(self):
        cost = self._cost_product()
        pack = self.env["uom.uom"].create({
            "name": "Pack 6 Site", "relative_factor": 6, "relative_uom_id": cost.uom_id.id})
        cost.uom_ids = pack
        order = self._order(self.site)
        order.action_confirm()
        bill = self._bill(cost, self.site)
        expense = order.order_line.filtered("is_expense")
        self._put_in_warranty()
        bill.button_draft()
        bill.invoice_line_ids.product_uom_id = pack  # tot 1, dar 1 pachet = 6 bucăți
        bill.action_post()
        self.assertLessEqual(expense.qty_delivered, 1, "Unitatea mai mare nu se refacturează")
        self.assertIn(order.name, bill.message_ids[:1].body)

    def test_18_reinvoice_withdrawn_before_lock_does_not_come_back(self):
        order = self._order(self.site)
        order.action_confirm()
        bill = self._bill(self._cost_product(), self.site)
        expense = order.order_line.filtered("is_expense")
        bill.button_cancel()  # retrasă cât șantierul era deschis
        self.assertFalse(bill.invoice_line_ids.site_reinvoice_line_id)
        self._put_in_warranty()
        bill.button_draft()
        bill.action_post()
        self.assertEqual(expense.qty_delivered, 0, "Refacturarea retrasă nu revine")
        self.assertIn(order.name, bill.message_ids[:1].body)

    def test_19_order_without_project_takes_no_reinvoice(self):
        order = self._order(analytic=self.site.account_id)
        order.action_confirm()
        self._put_in_warranty()
        with self.assertRaises(ValidationError):
            self.env["sale.order.line"].create({
                "order_id": order.id, "product_id": self._cost_product().id,
                "product_uom_qty": 1, "is_expense": True,
            })

    def test_20_order_without_project_reinvoices_its_open_site(self):
        order = self._order(analytic=self.other_site.account_id)
        self.env["sale.order.line"].create({
            "order_id": order.id, "product_id": self.service.id, "product_uom_qty": 1,
            "analytic_distribution": {str(self.site.account_id.id): 100},
        })
        order.action_confirm()
        self._put_in_warranty()
        cost = self._cost_product()
        self.env["sale.order.line"].create({
            "order_id": order.id, "product_id": cost.id, "product_uom_qty": 1, "is_expense": True,
            "analytic_distribution": {str(self.other_site.account_id.id): 100},
        })  # costul șantierului deschis al comenzii
        with self.assertRaises(ValidationError):
            self.env["sale.order.line"].create({
                "order_id": order.id, "product_id": cost.id, "product_uom_qty": 1, "is_expense": True,
            })

    def test_21_order_without_project_shared_non_site_account(self):
        dept = self.env["account.analytic.account"].create({
            "name": "Departament", "plan_id": self.env["account.analytic.plan"].create({"name": "Dept"}).id})
        order = self._order()
        order.order_line.analytic_distribution = {f"{self.site.account_id.id},{dept.id}": 100}
        order.action_confirm()
        self._put_in_warranty()
        with self.assertRaises(ValidationError):
            self.env["sale.order.line"].create({
                "order_id": order.id, "product_id": self._cost_product().id, "product_uom_qty": 1,
                "is_expense": True, "analytic_distribution": {str(dept.id): 100},
            })
