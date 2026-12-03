from odoo import models, fields
import random
import logging

_logger = logging.getLogger(__name__)


class ResCompany(models.Model):
    _inherit = "res.company"

    purchase_force_qty = fields.Boolean(string="Construction - Purchase Force Qty", help="Generate purchase from procurment regardless supply warehouse stock.")
    procure_services = fields.Boolean(
        string="Construction - RFQ for Services",
        help="Generate RFQ from procurement for service products.",
    )
    main_task_create = fields.Boolean(
        string="Create the Main Task",
        default=True,
        help="Create a main task on each new construction site, for the site organization costs. "
             "Off when the offers do not include the site organization.",
    )
    main_task_name = fields.Char(default=lambda self: self.env._("Construction Management"))

    def _generate_construction_demo_data(self):
        """
        Function called from XML to generate complex demo data for all construction site modules.
        """
        if self.env.company.id != self.id:
            # Run the function only for the main company to avoid duplication
            return

        _logger.info("Starting full demo data generation for construction sites...")
        env = self.env

        # --- BASE DATA PREPARATION ---
        Partener = env['res.partner']
        clienti_demo = Partener.search([('is_company', '=', True)], limit=2)
        furnizori_demo = Partener.search([('is_company', '=', True), ('id', 'not in', clienti_demo.ids)], limit=2)

        # References to static data from XML
        materiale = env['product.product'].search([('id', 'in', [
            env.ref('construction_site.product_product_cement').id,
            env.ref('construction_site.product_product_rebar').id,
            env.ref('construction_site.product_product_gravel').id,
            env.ref('construction_site.product_product_bricks').id
        ])])

        # Ensure suppliers for materials
        for mat in materiale:
            if not mat.seller_ids:
                mat.write({'seller_ids': [
                    (0, 0, {'partner_id': random.choice(furnizori_demo).id, 'price': random.uniform(10, 200)})]})

        proiecte = env['project.project'].search([])
        for proiect in proiecte:
            # --- POST-CREATION FLOWS ---

            sarcini_alese = random.sample(proiect.tasks.ids, min(len(proiect.tasks), 2))
            for sarcina_id in sarcini_alese:
                sarcina = env['project.task'].browse(sarcina_id)

                # Procurement
                aprov = env['project.site.procurement'].create({'project_id': proiect.id, 'task_id': sarcina.id,
                                                                'procurement_type': random.choice(
                                                                    ['in_site', 'in_supply_warehouse'])})
                aprov.load_materials_planned()
                aprov.executeProcurement()

        # Final processing of purchase orders
        achizitii = env['purchase.order'].search([('project_id', 'in', proiecte.ids)])
        for achizitie in achizitii.filtered(lambda p: p.state == 'draft'):
            achizitie.button_confirm()
            for picking in achizitie.picking_ids:
                picking.move_ids.write({'quantity': picking.move_ids.product_uom_qty})
                picking.button_validate()
            achizitie.action_create_invoice().action_post()

        _logger.info("Full demo data generation completed successfully.")
        return True