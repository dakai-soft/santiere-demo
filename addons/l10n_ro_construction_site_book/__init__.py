# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).


def post_init_hook(env):
    """The Romanian companies keep the Cartea tehnică a construcției, unless they chose a type."""
    book_type = env.ref("l10n_ro_construction_site_book.book_type_ctc")
    env["res.company"].search([
        ("account_fiscal_country_id.code", "=", "RO"), ("construction_book_type_id", "=", False),
    ]).construction_book_type_id = book_type
