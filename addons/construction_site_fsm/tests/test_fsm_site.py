# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestFsmSite(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({
            "name": "Clădire (test)", "is_construction_site": True, "company_id": cls.env.company.id,
        })

    def _closing(self, closing_type):
        return self.env["construction.site.closing"].create({
            "project_id": self.project.id, "closing_type": closing_type,
        })

    def test_warranty_closing_makes_site_fsm(self):
        closing = self._closing("warranty")
        closing._close_site()
        self.assertTrue(self.project.is_fsm, "Șantierul în garanție devine proiect Field Service.")
        self.assertEqual(self.project.stage_id, self.env.ref("construction_site_closing.project_stage_warranty"))
        task = self.env["project.task"].create({
            "name": "Infiltrație", "project_id": self.project.id, "under_warranty": True})
        self.assertTrue(task.is_fsm, "Intervenția e task Field Service al șantierului.")
        closing._reopen_site()
        self.assertFalse(self.project.is_fsm, "Redeschiderea anulează trecerea la Field Service.")

    def test_already_fsm_site_stays_fsm(self):
        self.project.is_fsm = True
        closing = self._closing("warranty")
        closing._close_site()
        self.assertFalse(closing.fsm_enabled)
        closing._reopen_site()
        self.assertTrue(self.project.is_fsm, "Nu se schimbă un proiect care era deja Field Service.")

    def test_definitive_closing_does_not_touch_fsm(self):
        closing = self._closing("definitive")
        closing._close_site()
        self.assertFalse(closing.fsm_enabled)
