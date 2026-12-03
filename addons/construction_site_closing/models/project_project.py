# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).

from odoo import api, fields, models
from odoo.fields import Domain


class Project(models.Model):
    _inherit = "project.project"

    site_closing_ids = fields.One2many(
        "construction.site.closing", "project_id", string="Site Closings",
        groups="construction_site.group_construction_manager",
    )
    site_closing_state = fields.Selection(
        [('new', "New"), ('reviewed', "Reviewed"), ('closed', "Closed")],
        compute="_compute_site_closing_state", string="Site Closing",
        groups="construction_site.group_construction_manager",
    )

    @api.depends('site_closing_ids.state')
    def _compute_site_closing_state(self):
        for project in self:
            project.site_closing_state = project.site_closing_ids[:1].state

    site_sales_locked = fields.Boolean(
        "Sales Locked", compute="_compute_site_sales_locked", store=True, index=True,
        help="Closed, archived or in warranty construction site: no sale can be added to it.",
    )

    @api.depends('is_construction_site', 'active', 'stage_id', 'site_closing_ids.state')
    def _compute_site_sales_locked(self):
        # Pe un șantier închis sau în garanție nu există vânzări: proiectul arhivat,
        # etapa Garanție (și mutat manual) sau închiderea făcută.
        warranty = self.env.ref('construction_site_closing.project_stage_warranty', raise_if_not_found=False)
        for project in self:
            project.site_sales_locked = project.is_construction_site and (
                not project.active
                or project.stage_id == warranty
                or 'closed' in project.sudo().site_closing_ids.mapped('state')
            )

    @api.model
    def _get_sales_locked_sites_of_accounts(self, account_ids):
        """Șantierele blocate ale conturilor analitice date.

        Un cont folosit și de un proiect activ deschis nu blochează: linia poate fi a
        acelui proiect.
        """
        Project = self.sudo().with_context(active_test=False)
        locked = Project.search([('account_id', 'in', list(account_ids)), ('site_sales_locked', '=', True)])
        if not locked:
            return locked
        open_accounts = Project.search([
            ('account_id', 'in', locked.account_id.ids),
            ('site_sales_locked', '=', False), ('active', '=', True),
        ]).account_id
        return locked.filtered(lambda project: project.account_id not in open_accounts)

    def action_open_site_closing(self):
        """Open the closing of the site, created on first use."""
        self.ensure_one()
        closing = self.site_closing_ids or self.env['construction.site.closing'].create({'project_id': self.id})
        closing.refresh_checks()
        return closing._get_records_action(context={})

    # ------------------------------------------------------------------
    # Site documents
    # ------------------------------------------------------------------
    def _get_site_locations(self):
        """All locations under the site warehouse, archived included."""
        self.ensure_one()
        if not self.warehouse_id:
            return self.env['stock.location']
        return self.env['stock.location'].with_context(active_test=False).search([
            ('id', 'child_of', self.warehouse_id.view_location_id.id),
        ])

    def _get_site_stock_locations(self):
        """Locations holding site stock: internal ones, without the consume location."""
        return self._get_site_locations().filtered(
            lambda loc: loc.usage in ('internal', 'transit') and loc != self.consume_loc_id
        )

    def _get_site_open_moves(self):
        # the consume location may be shared between sites: only moves touching
        # this warehouse count
        locations = self._get_site_locations()
        return self.env['stock.move'].search([
            ('state', 'not in', ('done', 'cancel')),
            '|',
            ('location_id', 'in', locations.ids),
            ('location_dest_id', 'in', locations.ids),
        ])

    def _get_site_consume_moves(self):
        """Done moves from the site stock to the consume location, and back."""
        stock = self._get_site_stock_locations()
        consume = self.consume_loc_id
        return self.env['stock.move'].search([
            ('state', '=', 'done'),
            '|',
            '&', ('location_id', 'in', stock.ids), ('location_dest_id', '=', consume.id),
            '&', ('location_id', '=', consume.id), ('location_dest_id', 'in', stock.ids),
        ])

    def _get_site_sale_orders(self):
        """Confirmed sales orders of the site: by sale item (billable project or not)
        or by the project analytic account."""
        self.ensure_one()
        orders = self._get_sale_orders() | self.sale_order_id
        if self.account_id:
            orders |= self.env['sale.order'].search([
                ('order_line.analytic_distribution', 'in', [self.account_id.id]),
            ])
        return orders.filtered(lambda order: order.state == 'sale')

    def _get_site_purchase_lines(self):
        """Confirmed purchase lines of the site: by project, task material or analytic account."""
        self.ensure_one()
        domain = Domain('project_id', '=', self.id) | Domain('task_product_ids.project_id', '=', self.id)
        if self.account_id:
            domain |= Domain('analytic_distribution', 'in', [self.account_id.id])
        return self.env['purchase.order.line'].search(Domain('state', '=', 'purchase') & domain)

    def _get_site_draft_moves(self, move_types, lines):
        """Draft invoices/bills of the site: on the analytic account or created
        from the given sale/purchase lines."""
        self.ensure_one()
        moves = lines.invoice_lines.move_id
        if self.account_id:
            moves |= self.env['account.move.line'].search([
                ('analytic_distribution', 'in', [self.account_id.id]),
                ('move_id.move_type', 'in', move_types),
            ]).move_id
        return moves.filtered(lambda move: move.state == 'draft' and move.move_type in move_types)
