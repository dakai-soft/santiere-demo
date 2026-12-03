# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import Command
from odoo.exceptions import AccessError
from odoo.service.model import get_public_method
from odoo.tests import Form, TransactionCase, new_test_user, tagged

HR = "hr.group_hr_user"
LINE_FORM = "construction_site_employee.project_task_employee_view_form"
COST_REPORT = "construction_site.action_cost_struct_construction_site"
HOURLY_FIELDS = ("hourly_cost", "hourly_cost_company")


@tagged("post_install", "-at_install")
class TestHourlyCostAccess(TransactionCase):
    """Costul orar al liniei de angajat, copiat din hr.employee.hourly_cost, e doar al
    ofiterilor HR. Costul planificat, conversia de moneda si raportul de costuri raman
    ale tuturor celor care lucreaza pe santier."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        project_user = "base.group_user,project.group_project_user"
        cls.project_user = new_test_user(cls.env, login="hc_project_user", groups=project_user)
        cls.team_leader = new_test_user(
            cls.env, login="hc_team_leader",
            groups=project_user + ",construction_site.group_construction_team_leader")
        cls.hr_officer = new_test_user(cls.env, login="hc_hr_officer", groups=f"{project_user},{HR}")
        # schimbarea monedei citeste si facturile sarcinii (project.task.
        # _effective_conversion_date, problema separata de HR): managerul de santier
        # are drept de facturare, nu si HR
        cls.site_manager = new_test_user(
            cls.env, login="hc_site_manager",
            groups="base.group_user,project.group_project_manager,construction_site.group_construction_manager,"
                   "account.group_account_invoice")
        cls.department = cls.env["hr.department"].create({"name": "HC Dept"})
        employee = cls.env["hr.employee"].create(
            {"name": "HC Worker", "hourly_cost": 50, "department_id": cls.department.id})
        cls.project = cls.env["project.project"].create(
            {"name": "HC Site", "is_construction_site": True, "user_id": cls.site_manager.id})
        cls.task = cls.env["project.task"].create({
            "name": "HC Task", "project_id": cls.project.id, "employee_ok": True,
            "task_employee_ids": [Command.create({"employee_id": employee.id, "planned_hours": 4})],
        })
        cls.line = cls.task.task_employee_ids

    def _line_arch(self, user):
        line = self.line.with_user(user)
        return line.get_views([(self.env.ref(LINE_FORM).id, "form")])["views"]["form"]["arch"]

    def _set_hours_in_task_form(self, user, hours):
        """Ore planificate schimbate din dialogul liniei, in formularul sarcinii."""
        with Form(self.task.with_user(user)) as task_form:
            with task_form.task_employee_ids.edit(0) as line_form:
                line_form.planned_hours = hours
                planned_cost = line_form.planned_cost
        return planned_cost

    def test_without_hr_hourly_cost_is_hidden_and_denied(self):
        for user in (self.project_user, self.team_leader):
            with self.subTest(login=user.login):
                self.assertFalse(user.has_group(HR))
                Form(self.task.with_user(user))
                line = self.line.with_user(user)
                self.assertNotIn('name="hourly_cost"', self._line_arch(user))
                self.assertEqual(Form(line, view=LINE_FORM).planned_cost, -200)
                for fname in HOURLY_FIELDS:
                    with self.assertRaises(AccessError):
                        line.read([fname])
                with self.assertRaises(AccessError):
                    self.department.with_user(user).read(["hourly_cost"])

    def test_hr_officer_sees_hourly_cost(self):
        self.assertIn('name="hourly_cost"', self._line_arch(self.hr_officer))
        line = self.line.with_user(self.hr_officer)
        self.assertEqual(Form(line, view=LINE_FORM).hourly_cost, 50)
        self.assertEqual(line.read(list(HOURLY_FIELDS))[0]["hourly_cost_company"], 50)
        self.assertEqual(self.department.with_user(self.hr_officer).hourly_cost, 50)

    def test_department_line_cost_without_hr(self):
        """Linia pe departament isi ia costul din hr.department.hourly_cost (camp HR)."""
        with Form(self.task.with_user(self.project_user)) as task_form:
            with task_form.task_employee_ids.new() as line_form:
                line_form.hr_department_id = self.department
                line_form.planned_hours = 2
                self.assertEqual(line_form.planned_cost, -100)
        self.assertEqual(self.task.task_employee_ids[-1].planned_cost, -100)

    def test_planned_cost_same_with_or_without_hr(self):
        for user, hours in ((self.project_user, 6), (self.team_leader, 7), (self.hr_officer, 8)):
            with self.subTest(login=user.login):
                self.assertEqual(self._set_hours_in_task_form(user, hours), -50 * hours)
                self.assertEqual(self.line.planned_hours, hours)
                self.assertEqual(self.line.planned_cost, -50 * hours)
                self.assertEqual(self.line.budget_line_id.amount, -50 * hours)

    def test_site_manager_without_hr_changes_project_currency(self):
        self.assertFalse(self.site_manager.has_group(HR))
        currency = self.env["res.currency"].create({"name": "HCX", "symbol": "H", "rounding": 0.01})
        self.env["res.currency.rate"].create(
            {"name": "2000-01-01", "currency_id": currency.id, "rate": 2.0})
        self.env["project.change.currency.wizard"].with_user(self.site_manager).create(
            {"project_id": self.project.id, "new_currency_id": currency.id}).action_confirm()
        self.assertEqual(self.task.currency_id, currency)
        self.assertEqual(self.line.hourly_cost, 100)
        self.assertEqual(self.line.planned_cost, -400)
        # istoricul conversiei poarta costul orar vechi si nou: tot camp HR
        with self.assertRaises(AccessError):
            self.line.with_user(self.project_user).read(["conversion_history"])
        history = self.line.with_user(self.hr_officer).conversion_history
        self.assertEqual(history[0]["changes"]["hourly_cost"]["to"], 100)
        copy = self.task.with_user(self.project_user).copy()
        self.assertEqual(len(copy.task_employee_ids), 1)
        self.assertFalse(copy.sudo().task_employee_ids.conversion_history)

    def test_convert_all_prices_is_not_a_backdoor(self):
        """Conversia ruleaza cu sudo doar in schimbarea monedei: nu e apelabila prin RPC
        si nu trece de dreptul de scriere al apelantului pe linie."""
        line = self.line.with_user(self.project_user)
        with self.assertRaises(AccessError):
            get_public_method(line, "convert_all_prices")
        company = self.env["res.company"].create({"name": "HC Other Co"})
        project = self.env["project.project"].create(
            {"name": "HC Other Site", "is_construction_site": True, "company_id": company.id})
        worker = self.env["hr.employee"].create(
            {"name": "HC Other Worker", "hourly_cost": 33, "company_id": company.id})
        task = self.env["project.task"].create({
            "name": "HC Other Task", "project_id": project.id,
            "task_employee_ids": [Command.create({"employee_id": worker.id, "planned_hours": 1})],
        })
        with self.assertRaises(AccessError):
            task.task_employee_ids.with_user(self.project_user).convert_all_prices()
        self.assertFalse(task.task_employee_ids.conversion_history)

    def test_cost_structure_report_without_hourly_cost_column(self):
        report = self.env["ir.actions.report"]
        html = report.with_user(self.project_user)._render_qweb_html(COST_REPORT, self.project.ids)[0].decode()
        self.assertIn("HC Worker", html)
        self.assertIn("-200.0", html)
        self.assertNotIn("Employee Cost/Hour", html)
        html = report.with_user(self.hr_officer)._render_qweb_html(COST_REPORT, self.project.ids)[0].decode()
        self.assertIn("Employee Cost/Hour", html)
