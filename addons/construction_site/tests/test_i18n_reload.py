# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from unittest.mock import patch

from odoo.modules.module import load_script
from odoo.tests import TransactionCase, tagged

MIGRATION = "construction_site/migrations/19.0.0.6.2/end-migration.py"
# the expense checkboxes of the task form and their label in ro.po
CHECKBOXES = {
    "product_ok": "Produse",
    "employee_ok": "Angajați",
    "equipment_ok": "Utilaje",
    "transport_ok": "Transport",
    "subcontracting_ok": "Subcontractare",
}


@tagged("post_install", "-at_install")
class TestTranslationReload(TransactionCase):
    """Migrarea 19.0.0.6.2 reîncarcă termenii ro_RO ai modulelor construction_site*
    peste cei din baza de date (o actualizare de modul nu îi suprascrie)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("ro_RO")
        cls.Task = cls.env["project.task"].with_context(lang="ro_RO")
        cls.checkboxes = {f: label for f, label in CHECKBOXES.items() if f in cls.Task._fields}

    def _migrate(self):
        load_script(MIGRATION, "construction_site_i18n_reload").migrate(self.env.cr, "19.0.0.6.1")

    def _plant(self):
        """Eticheta română a căsuțelor și a tabului „Products” din formularul sarcinii,
        înlocuită cu greșeala rămasă dintr-o versiune veche."""
        fields = self.env["ir.model.fields"].search([("model", "=", "project.task"), ("name", "in", list(self.checkboxes))])
        self.env.cr.execute(
            """UPDATE ir_model_fields SET field_description = field_description || '{"ro_RO": "Subcnotracting"}'
               WHERE id IN %s""", [tuple(fields.ids)])
        self.env.ref("construction_site.view_task_form2_inherited").update_field_translations(
            "arch_db", {"ro_RO": {"Products": "Subcnotracting"}})
        self.env.invalidate_all()
        self.env.registry.clear_all_caches()  # field labels: "stable" cache, views: "templates"
        return fields

    def test_overwrites_wrong_terms(self):
        """O etichetă greșită rămasă dintr-o versiune veche („Subcnotracting”) pe căsuțele
        de cheltuieli și pe tabul Produse al formularului este înlocuită cu traducerea din ro.po."""
        self._plant()
        self.assertEqual(self.Task.fields_get(["product_ok"])["product_ok"]["string"], "Subcnotracting")

        self._migrate()

        labels = {f: d["string"] for f, d in self.Task.fields_get(list(self.checkboxes)).items()}
        self.assertEqual(labels, self.checkboxes)
        arch = self.Task.get_views([(False, "form")])["views"]["form"]["arch"]
        self.assertIn('string="Produse"', arch)
        self.assertNotIn("Subcnotracting", arch)

    def test_without_romanian(self):
        """Fără limba română activă, migrarea nu atinge traducerile."""
        fields = self._plant()
        Lang = self.env["res.lang"]
        with patch.object(type(Lang), "_lang_get", return_value=Lang):
            self._migrate()
        self.env.cr.execute("SELECT DISTINCT field_description->>'ro_RO' FROM ir_model_fields WHERE id IN %s",
                            [tuple(fields.ids)])
        self.assertEqual(self.env.cr.fetchall(), [("Subcnotracting",)])
