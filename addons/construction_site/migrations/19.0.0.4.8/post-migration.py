# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Clientii santierelor revin la locatiile implicite de client si furnizor.

La generarea depozitului, clientul era pus ca partener pe depozit, iar Odoo
(ca pentru un depozit intercompanie) ii muta locatiile de client si de
furnizor pe tranzit: livrarile si predarile catre client plecau in tranzit.
Se reseteaza doar valorile egale cu tranzitul companiei, pe partenerii
depozitelor de santier care nu sunt companii ale grupului.
"""
from odoo import SUPERUSER_ID, api

FIELDS = ("property_stock_customer", "property_stock_supplier")


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    warehouses = env["stock.warehouse"].with_context(active_test=False).search(
        [("is_construction_site", "=", True), ("partner_id", "!=", False)]
    )
    companies = env["res.company"].search([])
    group_partners = companies.partner_id.commercial_partner_id
    partners = warehouses.partner_id.filtered(lambda p: p.commercial_partner_id not in group_partners)
    for company in companies:
        transit = company.internal_transit_location_id
        for partner in partners.with_company(company):
            reset = {
                name: partner._fields[name].get_company_dependent_fallback(partner).id
                for name in FIELDS if partner[name] == transit
            }
            if reset:
                partner.write(reset)
