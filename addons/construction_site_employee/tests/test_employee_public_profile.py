# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, new_test_user


class TestEmployeePublicProfile(TransactionCase):
    """A construction site executor has no read access on hr.employee.

    Such a user reads employees through the hr.employee.public fallback of
    hr.employee.fetch(), which prefetches every field the user is allowed to
    access and rejects the ones missing from hr.employee.public. Fields this
    module adds to hr.employee must therefore be restricted to
    hr.group_hr_user, otherwise reading any employee raises
    "The fields ... are not available for employee public profiles." and the
    employee attendance wizard becomes unusable.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.leader = new_test_user(
            cls.env,
            login="construction_executor",
            groups="base.group_user,construction_site.group_construction_team_leader",
        )
        cls.manager = cls.env["hr.employee"].create({
            "name": "Site Manager",
            "user_id": cls.leader.id,
            "company_id": cls.env.company.id,
        })
        cls.worker = cls.env["hr.employee"].create({
            "name": "Site Worker",
            "parent_id": cls.manager.id,
            "company_id": cls.env.company.id,
        })

    def test_sale_hour_price_is_restricted_to_hr_users(self):
        field = self.env["hr.employee"]._fields["sale_hour_price"]
        self.assertTrue(
            field.groups,
            "sale_hour_price is not on hr.employee.public, so it must declare "
            "groups=\"hr.group_hr_user\" to stay out of the public prefetch",
        )
        self.assertNotIn("sale_hour_price", self.env["hr.employee.public"]._fields)

    def test_executor_reads_employees_without_hr_access(self):
        self.assertFalse(self.leader.has_group("hr.group_hr_user"))
        worker = self.worker.with_user(self.leader)
        # Before the groups restriction on sale_hour_price this raised an
        # AccessError, because the prefetch asked hr.employee.public for a field
        # it does not have.
        self.assertEqual(worker.name, "Site Worker")
        self.assertEqual(worker.parent_id, self.manager.with_user(self.leader))

    def test_executor_reads_subordinates_like_the_attendance_wizard(self):
        manager = self.manager.with_user(self.leader)
        self.assertEqual(manager.child_ids.ids, self.worker.ids)
        # The wizard fills employee_ids with the manager and their subordinates,
        # then reads their public data in the list view.
        employees = manager | manager.child_ids
        self.assertEqual(
            employees.mapped("name"), ["Site Manager", "Site Worker"],
        )
