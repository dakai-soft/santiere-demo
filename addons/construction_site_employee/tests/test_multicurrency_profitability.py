# -*- coding: utf-8 -*-
# Verifies the company-currency (e.g. RON) profitability figures: a project
# in a currency different from the company currency must keep its
# project-currency amounts AND expose the same amounts converted to the
# company currency, so the global report can aggregate across currencies.
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMulticurrencyProfitability(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company_currency = cls.company.currency_id

        # Project currency, distinct from the company currency, with a fixed
        # rate: 1 company-currency unit = 2 project-currency units.
        cls.proj_currency = cls.env["res.currency"].create({
            "name": "MCT",
            "symbol": "M",
            "rounding": 0.01,
        })
        cls.env["res.currency.rate"].create({
            "name": "2000-01-01",
            "currency_id": cls.proj_currency.id,
            "company_id": cls.company.id,
            "rate": 2.0,
        })
        cls.pricelist = cls.env["product.pricelist"].create({
            "name": "MCT Pricelist",
            "currency_id": cls.proj_currency.id,
        })
        # pricelist_id (and hence the project/task currency) is computed from
        # the partner's pricelist - see project.project._setPriceList.
        cls.partner = cls.env["res.partner"].create({
            "name": "MCT Partner",
            "property_product_pricelist": cls.pricelist.id,
        })
        cls.project = cls.env["project.project"].create({
            "name": "Multicurrency Project",
            "partner_id": cls.partner.id,
        })

        cls.department = cls.env["hr.department"].create({"name": "MCT Dept"})
        cls.employee = cls.env["hr.employee"].create({
            "name": "MCT Employee",
            "department_id": cls.department.id,
            "hourly_cost": 50,                       # in company currency
            "currency_id": cls.company_currency.id,
            "company_id": cls.company.id,
        })
        cls.task = cls.env["project.task"].create({
            "name": "MCT Task",
            "project_id": cls.project.id,
        })

    def test_currency_fields_resolved(self):
        """The task uses the project currency, and exposes the company one."""
        self.assertEqual(
            self.project.pricelist_id, self.pricelist,
            "Project pricelist should be taken from the partner.")
        self.assertEqual(
            self.task.currency_id, self.proj_currency,
            "Task currency must be the project (pricelist) currency.")
        self.assertEqual(
            self.task.company_currency_id, self.company_currency,
            "company_currency_id must be the company currency.")
        self.assertNotEqual(self.proj_currency, self.company_currency)

    def test_convert_helpers(self):
        """convert_price targets the project currency; convert_company the
        company currency (rate: 1 company = 2 project)."""
        task = self.task
        # company -> project currency (x2)
        self.assertAlmostEqual(
            task.convert_price(100.0, self.company_currency), 200.0, places=2)
        # company -> company currency (identity)
        self.assertAlmostEqual(
            task.convert_company(100.0, self.company_currency), 100.0, places=2)
        # project currency -> company currency (/2)
        self.assertAlmostEqual(
            task.convert_company(100.0, self.proj_currency), 50.0, places=2)
        # same currency short-circuits to the input value
        self.assertEqual(
            task.convert_company(123.45, self.company_currency), 123.45)

    def test_employee_cost_company_and_rollup(self):
        """The employee planned cost exists both in the project currency and in
        the company currency, and rolls up into the task totals."""
        line = self.env["project.task.employee"].create({
            "task_id": self.task.id,
            "employee_id": self.employee.id,
            "hr_department_id": self.department.id,
            "planned_hours": 4,
        })
        # Recompute deterministically (matches the existing employee test style).
        line._compute_hourly_cost()
        line._compute_planned_cost()
        line._compute_effective_cost()
        self.task._compute_employee_cost()

        # hourly_cost source is 50 in the company currency:
        #   project currency (x2): 100  -> planned = -4 * 100 = -400
        #   company currency      :  50  -> planned = -4 *  50 = -200
        self.assertAlmostEqual(line.hourly_cost, 100.0, places=2)
        self.assertAlmostEqual(line.hourly_cost_company, 50.0, places=2)
        self.assertAlmostEqual(line.planned_cost, -400.0, places=2)
        self.assertAlmostEqual(line.planned_cost_company, -200.0, places=2)

        # Task aggregate
        self.assertAlmostEqual(self.task.employee_planned_cost, -400.0, places=2)
        self.assertAlmostEqual(self.task.employee_planned_cost_company, -200.0, places=2)

        # Roll-up into the task planned cost (project vs company currency)
        self.assertAlmostEqual(self.task.planned_cost, -400.0, places=2)
        self.assertAlmostEqual(self.task.planned_cost_company, -200.0, places=2)

        # The invariant the global report relies on: the company-currency value
        # is the project-currency value converted back at the same rate.
        self.assertAlmostEqual(
            self.task.planned_cost_company, self.task.planned_cost / 2.0, places=2)
        # And the company-currency figure must differ from the raw project one,
        # otherwise nothing was actually converted.
        self.assertNotAlmostEqual(
            self.task.planned_cost_company, self.task.planned_cost, places=2)

    def test_no_revenue_means_zero_company_revenue(self):
        """Without posted invoices the company revenue is zero (not NaN/None)."""
        self.assertEqual(self.task.revenue_company, 0.0)
        self.assertEqual(self.task.planned_revenue_company, 0.0)
