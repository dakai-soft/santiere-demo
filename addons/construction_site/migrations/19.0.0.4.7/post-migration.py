# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Executorul de santier nu mai implica administrarea altor aplicatii.

`(4, ...)` din XML nu se anuleaza la scoaterea din fisier: implicatiile raman
in baza. Se scot aici, inclusiv Achizitii: Administrator, ramas dintr-o
versiune mai veche. Grupurile atribuite direct utilizatorilor nu se ating.
"""
from odoo import SUPERUSER_ID, api

ADMIN = ("account.group_account_manager", "stock.group_stock_manager", "purchase.group_purchase_manager")


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    executor = env.ref("construction_site.group_construction_team_leader")
    admin = env["res.groups"].browse([env.ref(xmlid).id for xmlid in ADMIN])
    executor.implied_ids -= admin
