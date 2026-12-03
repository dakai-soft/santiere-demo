# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Reload the Romanian terms of the construction_site* modules over the stored ones.

    An upgrade loads the translations without overwriting them: a wrong term
    ("Subcnotracting") or one lost from an old ro.po stays in the database. The end stage
    runs after every module is upgraded, so the records carry their current source terms.
    The field labels and the views are cached outside the default cache: cleared as well.
    """
    env = api.Environment(cr, SUPERUSER_ID, {})
    if not env["res.lang"]._lang_get("ro_RO"):
        return
    Module = env["ir.module.module"]
    names = Module.search([("name", "=like", "construction_site%"), ("state", "=", "installed")]).mapped("name")
    Module._load_module_terms(names, ["ro_RO"], overwrite=True)
    env.registry.clear_all_caches()
