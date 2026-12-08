# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).


def migrate(cr, version):
    """The chapters become heading rows of the book: the uniqueness of the documents moves to a
    partial index (the headings have no file)."""
    cr.execute("ALTER TABLE construction_book_line DROP CONSTRAINT IF EXISTS construction_book_line_attachment_uniq")
