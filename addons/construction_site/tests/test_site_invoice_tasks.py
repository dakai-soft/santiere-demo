# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestSiteInvoiceTasks(AccountTestInvoicingCommon):
    """Tasks proposed by the settlement wizard opened from a task:
    the uninvoiced leaves of its tree.

    Site
    ├── Earthworks          (draft customer invoice -> excluded)
    └── Structure
        ├── Foundations     (cancelled customer invoice -> proposed again)
        └── Walls           (no invoice -> proposed)
    """

    @classmethod
    def get_default_groups(cls):
        return super().get_default_groups() | cls.quick_ref("project.group_project_manager")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Task = cls.env["project.task"]
        cls.project = cls.env["project.project"].create({"name": "Site project"})
        cls.root = Task.create({"name": "Site", "project_id": cls.project.id})
        cls.earthworks, cls.structure = Task.create([
            {"name": name, "project_id": cls.project.id, "parent_id": cls.root.id}
            for name in ("Earthworks", "Structure")
        ])
        cls.foundations, cls.walls = Task.create([
            {"name": name, "project_id": cls.project.id, "parent_id": cls.structure.id}
            for name in ("Foundations", "Walls")
        ])
        cls._invoice_task(cls.earthworks)
        cls._invoice_task(cls.foundations).button_cancel()

    @classmethod
    def _invoice_task(cls, task):
        invoice = cls.init_invoice("out_invoice", amounts=[100.0])
        invoice.invoice_line_ids.task_id = task
        return invoice

    def _proposed(self, task):
        res = self.env["project.site.invoice"].with_context(
            default_task_id=task.id, default_project_id=self.project.id,
        ).default_get(["task_id", "project_id", "task_ids"])
        [(_command, _id, task_ids)] = res["task_ids"]
        return self.env["project.task"].browse(task_ids)

    def test_from_root_task(self):
        self.assertEqual(self._proposed(self.root), self.foundations | self.walls)

    def test_from_subtask(self):
        self.assertEqual(self._proposed(self.structure), self.foundations | self.walls)

    def test_from_leaf_task(self):
        self.assertEqual(self._proposed(self.walls), self.walls)
        self.assertFalse(self._proposed(self.earthworks))
