# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models

# Materiale de natura obiectelor de inventar / cheltuieli privind ele (OMFP 1802/2014)
INTERNAL_USE_ACCOUNTS = {
    "l10n_ro_property_stock_valuation_account_id": "303",
    "l10n_ro_property_account_expense_location_id": "603",
}


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    def _after_create_internal_use(self):
        super()._after_create_internal_use()
        self._l10n_ro_setup_internal_use()

    def _l10n_ro_setup_internal_use(self):
        """The internal use stock is valued on 303 and given into use on 603 (603 = 303,
        plus 8035 = 899 off balance); the usage giving of the site starts from it."""
        for warehouse in self.filtered("internal_use_location_id"):
            company = warehouse.company_id
            if not company.l10n_ro_accounting:
                continue
            location = warehouse.internal_use_location_id.sudo().with_company(company)
            Account = self.env["account.account"].sudo().with_company(company)
            values = {}
            for field, prefix in INTERNAL_USE_ACCOUNTS.items():
                if location[field]:
                    continue
                account = Account.search([
                    *Account._check_company_domain(company), ("code", "=like", f"{prefix}%"),
                ], order="code", limit=1)
                if account:
                    values[field] = account.id
            if values:
                location.write(values)
            if warehouse.l10n_ro_usage_type_id:
                warehouse.l10n_ro_usage_type_id.sudo().default_location_src_id = location


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _get_product_accounts(self):
        """The accounts of the internal use location apply to every product, whatever its
        category: what the site uses is an inventory object, not a material of the work."""
        accounts = super()._get_product_accounts()
        move = self.env.context.get("l10n_ro_stock_move")
        if not move or not move.is_l10n_ro_record or self.categ_id.l10n_ro_stock_account_change:
            return accounts
        location = next((loc for loc in (move.location_id, move.location_dest_id)
                         if loc.usage == "internal" and loc._is_site_internal_use()), None)
        if not location:
            return accounts
        location = location.with_company(move.company_id)
        if location.l10n_ro_property_stock_valuation_account_id:
            accounts["stock_valuation"] = location.l10n_ro_property_stock_valuation_account_id
        if (location == move.location_id and location.l10n_ro_property_account_expense_location_id
                and move.l10n_ro_move_type != "internal_transfer"):
            accounts["expense"] = location.l10n_ro_property_account_expense_location_id
        return accounts
