# -*- coding: utf-8 -*-
# The "Edit product price" flag of a project (task_edit_price) must also let
# users type the planned cost of a subcontracting line by hand, the same way it
# already works for the material lines of construction_site. The flag used to
# force planned_cost to 0, so the cost typed by the user was wiped on the next
# recompute.
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSubcontractingTaskEditPrice(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plan = cls.env["account.analytic.plan"].create({"name": "Edit Price Plan"})
        cls.analytic_account = cls.env["account.analytic.account"].create({
            "name": "Edit Price Analytic Account",
            "plan_id": cls.plan.id,
        })
        cls.product = cls.env["product.product"].create({
            "name": "Subcontracted Work",
        })

    def _make_task(self, task_edit_price):
        project = self.env["project.project"].create({
            "name": "Edit Price Project",
            "account_id": self.analytic_account.id,
            "task_edit_price": task_edit_price,
        })
        return self.env["project.task"].create({
            "name": "Edit Price Task",
            "project_id": project.id,
        })

    def _make_line(self, task, **values):
        line_values = {
            "task_id": task.id,
            "product_id": self.product.id,
            "planned_qty": 10.0,
            "planned_cost_unit": 100,
        }
        line_values.update(values)
        return self.env["project.task.subcontracting"].create(line_values)

    def test_planned_cost_is_derived_without_the_flag(self):
        """Without task_edit_price the planned cost stays quantity x unit cost."""
        line = self._make_line(self._make_task(False))
        self.assertEqual(line.planned_cost, -1000.0)

        line.planned_qty = 12.0
        self.assertEqual(line.planned_cost, -1200.0)

    def test_manual_planned_cost_survives_creation(self):
        """With task_edit_price the cost typed on the line is kept, not zeroed."""
        line = self._make_line(self._make_task(True), planned_cost=-5000.0)
        self.assertEqual(line.planned_cost, -5000.0)

    def test_manual_planned_cost_survives_a_recompute(self):
        """Editing a dependency must not discard the manually entered cost."""
        task = self._make_task(True)
        line = self._make_line(task, planned_cost=-5000.0)

        # planned_qty and planned_cost_unit are dependencies of the compute:
        # before the fix each of these writes reset planned_cost to 0.
        line.planned_qty = 12.0
        self.assertEqual(line.planned_cost, -5000.0)

        line.planned_cost_unit = 250
        self.assertEqual(line.planned_cost, -5000.0)

        # ... and the task roll-up follows the manual cost.
        self.assertEqual(task.subcontracting_planned_cost, -5000.0)

    def test_manual_planned_cost_survives_an_onchange(self):
        """Editing the line in the UI must not reset the cost to 0.

        An onchange works on a new record whose origin is the edited line. For a
        computed field that is readonly, Odoo recomputes it there instead of
        taking the value from the origin, and the compute below assigns nothing,
        so the field fell back to 0 and that 0 was what reached the save.
        """
        line = self._make_line(self._make_task(True), planned_cost=-5000.0)

        onchange_line = self.env["project.task.subcontracting"].new(
            {"planned_qty": 12.0}, origin=line)
        self.assertEqual(onchange_line.planned_cost, -5000.0)

    def test_manual_planned_cost_can_be_rewritten(self):
        """A manual cost stays editable once it has been set."""
        line = self._make_line(self._make_task(True), planned_cost=-5000.0)

        line.planned_cost = -7500.0
        self.assertEqual(line.planned_cost, -7500.0)
