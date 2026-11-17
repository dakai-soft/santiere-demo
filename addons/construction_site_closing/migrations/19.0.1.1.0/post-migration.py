# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Inchiderile deja facute erau toate definitive: santierul e arhivat."""


def migrate(cr, version):
    cr.execute("UPDATE construction_site_closing SET site_archived = TRUE WHERE state = 'closed'")
