# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from lxml import etree

from odoo import Command
from odoo.tests import Form, TransactionCase, new_test_user, tagged

DOC_BUTTONS = {"action_open_deviz", "action_open_work_statements"}
TIMESHEET = "hr_timesheet.group_hr_timesheet_user"


@tagged("post_install", "-at_install")
class TestAccessRights(TransactionCase):
    """Devizele si situatiile se citesc doar de echipa de santier (ACL); formularul
    proiectului se deschide pentru orice utilizator de proiect, iar butoanele lor apar
    doar celor care le pot citi."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({"name": "WS Rights", "is_construction_site": True})
        cls.env["construction.deviz"].create({"project_id": cls.project.id})

    def _user(self, login, *groups):
        return new_test_user(
            self.env, login=login, groups=",".join(("base.group_user", "project.group_project_user") + groups))

    def _doc_buttons(self, project):
        arch = etree.fromstring(project.get_views([(False, "form")])["views"]["form"]["arch"])
        return {button.get("name") for button in arch.iter("button")} & DOC_BUTTONS

    def test_project_form_without_site_rights(self):
        for login, groups in (("ws_project", ()), ("ws_timesheet", (TIMESHEET,)),
                              ("ws_stock", (TIMESHEET, "stock.group_stock_user"))):
            project = self.project.with_user(self._user(login, *groups))
            with self.subTest(login=login):
                Form(project)
                self.assertFalse(self._doc_buttons(project))

    def test_site_team_sees_construction_documents(self):
        for login, group in (("ws_employee", "construction_site.group_construction_employee"),
                             ("ws_leader", "construction_site.group_construction_team_leader")):
            project = self.project.with_user(self._user(login, TIMESHEET, group))
            with self.subTest(login=login):
                self.assertEqual(Form(project).deviz_count, 1)
                self.assertEqual(self._doc_buttons(project), DOC_BUTTONS)

    def test_labor_rate_without_hr_rights(self):
        """Costul orar al liniei de angajat e camp HR: devizul il citeste ca sudo pentru
        echipa de santier care il intocmeste."""
        if "task_employee_ids" not in self.env["project.task"]._fields:
            self.skipTest("construction_site_employee nu e instalat")
        employee = self.env["hr.employee"].create({"name": "WS Worker", "hourly_cost": 40})
        task = self.env["project.task"].create({
            "name": "WS Labor", "project_id": self.project.id,
            "task_employee_ids": [Command.create({"employee_id": employee.id, "planned_hours": 2})],
        })
        leader = self._user("ws_rate_leader", "construction_site.group_construction_team_leader")
        self.assertFalse(leader.has_group("hr.group_hr_user"))
        self.assertEqual(task.with_user(leader)._deviz_labor_rate(), 40)
        rows = self.env["construction.resource.extractor"].with_user(leader)._extract_budget_rows(task)
        self.assertEqual([row["price_unit"] for row in rows if row["category"] == "labor"], [40])
