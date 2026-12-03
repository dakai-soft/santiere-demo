# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import RedirectWarning, UserError
from odoo.tools import format_amount


class ConstructionSiteClosing(models.Model):
    """Closing of a construction site, on the model of the Odoo period closing
    (account.return): checks refreshed from the data, reviewed one by one,
    a validation once every check passes, then the closing itself."""
    _name = "construction.site.closing"
    _description = "Construction Site Closing"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"
    _check_company_auto = True

    name = fields.Char(compute="_compute_name", store=True)
    project_id = fields.Many2one(
        "project.project", required=True, readonly=True, index=True, ondelete="cascade",
        domain=[('is_construction_site', '=', True)], context={'active_test': False},
    )
    company_id = fields.Many2one(
        "res.company", compute="_compute_company_id", store=True, readonly=True,
    )
    currency_id = fields.Many2one(related="company_id.currency_id")
    warehouse_id = fields.Many2one(related="project_id.warehouse_id")
    state = fields.Selection(
        [
            ('new', "New"),
            ('reviewed', "Reviewed"),
            ('closed', "Closed"),
        ],
        default='new', required=True, readonly=True, tracking=True, copy=False,
    )
    check_ids = fields.One2many("construction.site.closing.check", "closing_id", string="Checks")
    unresolved_check_count = fields.Integer("Issues", compute="_compute_check_counts")
    resolved_check_count = fields.Integer("Passed", compute="_compute_check_counts")
    archive_analytic = fields.Boolean(
        "Archive Analytic Account", default=True,
        help="On closing, archive the project analytic account if no other active project uses it.",
    )
    closing_type = fields.Selection(
        [
            ('warranty', "With Warranty"),
            ('definitive', "Definitive"),
        ],
        default='definitive', required=True, tracking=True,
        help="With Warranty: the project moves to the Warranty stage, the project and the warehouse "
             "stay active until the definitive closing.\n"
             "Definitive: the warehouse, the project with its tasks and the analytic account are archived.",
    )
    site_archived = fields.Boolean(
        readonly=True, copy=False, help="The warehouse and the project are archived: the definitive closing is done.",
    )
    previous_stage_id = fields.Many2one(
        "project.project.stage", readonly=True, copy=False,
        help="Stage of the project before the closing, restored on reopening.",
    )
    analytic_archived = fields.Boolean(readonly=True, copy=False)
    reviewed_date = fields.Date(readonly=True, copy=False, tracking=True)
    reviewed_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    closed_date = fields.Date(readonly=True, copy=False, tracking=True)
    warranty_months = fields.Integer(
        "Warranty (months)", default=24, tracking=True,
        help="Warranty period after the reception (closing with warranty).",
    )
    warranty_end_date = fields.Date(
        compute="_compute_warranty_end_date", store=True, tracking=True,
        help="End of the warranty: closing date + warranty months. "
             "At this date the site can be closed definitively.",
    )
    closed_by_id = fields.Many2one("res.users", readonly=True, copy=False)

    _project_uniq = models.Constraint("unique(project_id)", "A construction site has a single closing.")

    @api.depends('closing_type', 'closed_date', 'warranty_months')
    def _compute_warranty_end_date(self):
        for closing in self:
            closing.warranty_end_date = (
                closing.closing_type == 'warranty' and closing.closed_date
                and fields.Date.add(closing.closed_date, months=closing.warranty_months)
            )

    @api.depends('project_id.name')
    def _compute_name(self):
        for closing in self:
            closing.name = _("Closing %s", closing.project_id.name)

    @api.depends('project_id.company_id')
    def _compute_company_id(self):
        for closing in self:
            closing.company_id = closing.project_id.company_id or self.env.company

    @api.depends('check_ids.result')
    def _compute_check_counts(self):
        for closing in self:
            issues = len(closing.check_ids.filtered(lambda check: check.result in ('todo', 'anomaly')))
            closing.unresolved_check_count = issues
            closing.resolved_check_count = len(closing.check_ids) - issues

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------
    def refresh_checks(self):
        """Recompute the checks of the closings still open, keeping the results set by hand."""
        Check = self.env['construction.site.closing.check']
        for closing in self.filtered(lambda closing: closing.state == 'new'):
            checks_by_code = {check.code: check for check in closing.check_ids}
            vals_list = closing._run_checks()
            to_create = []
            for sequence, vals in enumerate(vals_list):
                vals['sequence'] = sequence
                check = checks_by_code.pop(vals['code'], None)
                if not check:
                    to_create.append({**vals, 'closing_id': closing.id})
                    continue
                if not check.refresh_result:
                    vals.pop('result')
                check.write(vals)
            Check.create(to_create)
            Check.union(*checks_by_code.values()).unlink()

    def _run_checks(self):
        """Values of every check: the extension point for more checks."""
        self.ensure_one()
        return self._check_suite_stock() + self._check_suite_accounting() + self._check_suite_invoicing()

    def _amount(self, amount):
        return format_amount(self.env, amount, self.currency_id)

    def _company_amount(self, lines, amount):
        """Sum ``amount(line)`` converted from the line currency to the company currency."""
        today = fields.Date.context_today(self)
        return sum(
            line.currency_id._convert(amount(line), self.currency_id, self.company_id, today)
            for line in lines
        )

    def _check_vals(self, code, section, name, records, anomaly, message, records_name=None):
        """Values of a check on ``records``, which the check opens."""
        action = False
        if records:
            action = records._get_records_action(name=records_name or name, context={})
            if records._name == 'stock.quant':
                action.update(views=[(False, 'list')], domain=[('id', 'in', records.ids)])
                action.pop('res_id', None)
        return {
            'code': code,
            'section': section,
            'name': name,
            'message': message,
            'result': 'anomaly' if anomaly else 'reviewed',
            'records_count': len(records),
            'action': action,
        }

    def _get_stock_quants(self):
        return self.env['stock.quant'].sudo().search([
            ('location_id', 'in', self.project_id._get_site_stock_locations().ids),
            ('quantity', '!=', 0),
        ])

    def _get_open_operations(self):
        """Ongoing operations of the site: the transfers, or the moves if some have no transfer."""
        moves = self.project_id._get_site_open_moves()
        return moves if moves.filtered(lambda move: not move.picking_id) else moves.picking_id

    def _check_suite_stock(self):
        project = self.project_id
        quants = self._get_stock_quants()
        operations = self._get_open_operations()
        tasks = project.task_ids
        # need_consume has no dependencies: drop the cached value
        tasks.invalidate_recordset(['need_consume'])
        to_consume = tasks.filtered('need_consume')
        return [
            self._check_vals(
                'stock_remaining', 'stock', _("No stock left on site"), quants.sudo(False), quants,
                _("%(count)s product(s) still in the site warehouse.", count=len(quants.product_id))
                if quants else _("The site warehouse holds no stock."),
                records_name=_("Remaining Stock"),
            ),
            self._check_vals(
                'stock_open_moves', 'stock', _("No ongoing operation"), operations, operations,
                _("Transfers to or from the site are not validated: validate or cancel them.")
                if operations else _("Every transfer of the site is done or cancelled."),
                records_name=_("Ongoing Operations"),
            ),
            self._check_vals(
                'stock_to_consume', 'stock', _("Received materials consumed or returned"), to_consume, to_consume,
                _("%(count)s task(s) with received materials neither consumed nor returned.", count=len(to_consume))
                if to_consume else _("Every received material is consumed or returned."),
                records_name=_("Tasks with Materials to Consume"),
            ),
        ]

    def _check_suite_accounting(self):
        project = self.project_id
        stock_value = sum(self._get_stock_quants().mapped('value'))
        moves = project._get_site_consume_moves().sudo()
        back = moves.filtered(lambda m: m.location_id == project.consume_loc_id)
        consumed = sum((moves - back).mapped('value')) - sum(back.mapped('value'))
        real_time = moves.filtered(lambda m: m._should_create_account_move())
        # a move without value (zero cost, goods held for an owner) gets no journal entry
        unposted = real_time.filtered(
            lambda m: not self.currency_id.is_zero(m.value) and m.account_move_id.state != 'posted'
        )
        consumption = self._check_vals(
            'accounting_consumption', 'accounting', _("Consumptions posted in accounting"),
            unposted.sudo(False), unposted,
            _("%(count)s consumption(s) without a posted journal entry.", count=len(unposted)) if unposted
            else _("Consumed value %(value)s, posted in accounting.", value=self._amount(consumed)),
            records_name=_("Unposted Consumptions"),
        )
        if moves and not real_time:
            # periodic valuation: nothing to compare, the accountant checks it at the inventory closing
            consumption.update({
                'result': 'todo',
                'message': _(
                    "Consumed value %(value)s. Periodic valuation: consumptions have no journal entry, "
                    "check them at the inventory closing.", value=self._amount(consumed),
                ),
                'records_count': len(moves),
                'action': moves.sudo(False)._get_records_action(name=_("Consumed Materials"), context={}),
            })
        elif not moves:
            consumption['message'] = _("No consumption on site.")
        return [
            self._check_vals(
                'accounting_stock_value', 'accounting', _("No stock value left on site"),
                self._get_stock_quants().sudo(False), not self.currency_id.is_zero(stock_value),
                _("Stock value left on site: %(value)s.", value=self._amount(stock_value)),
            ),
            consumption,
        ]

    def _check_suite_invoicing(self):
        # read only: the site administrator checks sales and purchases without their rights
        project = self.project_id.sudo()
        Move = self.env['account.move'].sudo()
        orders = project._get_site_sale_orders()
        sale_lines = orders.order_line.filtered(lambda line: not line.display_type)
        to_invoice = sale_lines.filtered(lambda line: not line.currency_id.is_zero(line.untaxed_amount_to_invoice))
        draft_invoices = project._get_site_draft_moves(Move.get_sale_types(), sale_lines)
        purchase_lines = project._get_site_purchase_lines()
        to_receive = purchase_lines.filtered(
            lambda line: (line.product_id.type == 'consu' or line.product_id.purchase_method == 'receive')
            and line.product_uom_id.compare(line.qty_received, line.product_qty) < 0
        )
        to_bill = purchase_lines.filtered(lambda line: not line.product_uom_id.is_zero(line.qty_to_invoice))
        draft_bills = project._get_site_draft_moves(Move.get_purchase_types(), purchase_lines)
        checks = [
            self._check_vals(
                'sale_to_invoice', 'invoicing', _("Sales orders invoiced"), to_invoice.order_id, to_invoice,
                _(
                    "Ordered %(ordered)s, invoiced %(invoiced)s, left to invoice %(left)s.",
                    ordered=self._amount(self._company_amount(sale_lines, lambda line: line.price_subtotal)),
                    invoiced=self._amount(self._company_amount(sale_lines, lambda line: line.untaxed_amount_invoiced)),
                    left=self._amount(self._company_amount(sale_lines, lambda line: line.untaxed_amount_to_invoice)),
                ) if orders else _("No confirmed sales order on the site."),
                records_name=_("Sales Orders to Invoice"),
            ),
        ]
        checks += self._check_suite_settlement()
        checks += [
            self._check_vals(
                'sale_draft_invoices', 'invoicing', _("No draft customer invoice"), draft_invoices, draft_invoices,
                _("%(count)s customer invoice(s) in draft.", count=len(draft_invoices)) if draft_invoices
                else _("No customer invoice in draft."),
            ),
            self._check_vals(
                'purchase_to_receive', 'invoicing', _("Purchases received"), to_receive, to_receive,
                _(
                    "%(count)s purchase line(s) not fully received, value %(value)s.", count=len(to_receive),
                    value=self._amount(self._company_amount(
                        to_receive, lambda line: (line.product_qty - line.qty_received) * line.price_unit,
                    )),
                ) if to_receive else _("Every purchased good is received."),
                records_name=_("Purchase Lines to Receive"),
            ),
            self._check_vals(
                'purchase_to_bill', 'invoicing', _("Purchases billed"), to_bill, to_bill,
                _(
                    "Ordered %(ordered)s; %(count)s purchase line(s) left to bill, value %(value)s.",
                    ordered=self._amount(self._company_amount(purchase_lines, lambda line: line.price_subtotal)),
                    count=len(to_bill),
                    value=self._amount(self._company_amount(to_bill, lambda line: line.qty_to_invoice * line.price_unit)),
                ) if purchase_lines else _("No confirmed purchase on the site."),
                records_name=_("Purchase Lines to Bill"),
            ),
            self._check_vals(
                'purchase_draft_bills', 'invoicing', _("No draft vendor bill"), draft_bills, draft_bills,
                _("%(count)s vendor bill(s) in draft.", count=len(draft_bills)) if draft_bills
                else _("No vendor bill in draft."),
            ),
        ]
        return checks

    def _check_suite_settlement(self):
        """Settlement (project.site.invoice) of construction_site: only for sites invoiced through it."""
        project = self.project_id.sudo()
        if not self.env['project.site.invoice'].sudo().search_count(
            ['|', ('project_id', '=', project.id), ('task_id.project_id', '=', project.id)], limit=1,
        ):
            return []
        tasks = project.task_ids.filtered(lambda task: not task.parent_id)
        left = tasks.filtered(
            lambda task: self.currency_id.compare_amounts(task.planned_revenue_company, task.revenue_company) > 0
        )
        return [self._check_vals(
            'sale_settlement', 'invoicing', _("Settlement invoiced"), left, left,
            _(
                "Task value %(planned)s, invoiced %(invoiced)s.",
                planned=self._amount(sum(tasks.mapped('planned_revenue_company'))),
                invoiced=self._amount(sum(tasks.mapped('revenue_company'))),
            ),
            records_name=_("Tasks to Invoice"),
        )]

    # ------------------------------------------------------------------
    # Site stock actions
    # ------------------------------------------------------------------
    def _post_on_project(self, body):
        # the author stays the current user, who may not be allowed to write on the project
        self.project_id.sudo().message_post(body=body)

    def _check_state(self, state):
        if any(closing.state != state for closing in self):
            raise UserError(_("This action is not available in the current state of the closing."))

    def _check_no_open_moves(self):
        # consumed and returned quantities count only done moves: a second run would double them
        operations = self._get_open_operations()
        if not operations:
            return
        names = operations[:10].mapped('display_name')
        if len(operations) > 10:
            names.append("...")
        raise RedirectWarning(
            _(
                "The site has ongoing operations:\n%(operations)s\n"
                "Validate or cancel them before creating new consumptions or returns.",
                operations="\n".join("- %s" % name for name in names),
            ),
            operations._get_records_action(name=_("Ongoing Operations"), context={}),
            _("Show Ongoing Operations"),
        )

    def action_refresh_checks(self):
        self._check_state('new')
        self.refresh_checks()

    def action_consume_remaining(self):
        self.ensure_one()
        self._check_state('new')
        self._check_no_open_moves()
        tasks = self.project_id.task_ids
        tasks.invalidate_recordset(['need_consume'])
        tasks = tasks.filtered('need_consume')
        if not tasks:
            raise UserError(_("There are no received materials left to consume."))
        tasks.consumeProducts(force=True)
        self.refresh_checks()

    def action_return_remaining(self):
        self.ensure_one()
        self._check_state('new')
        self._check_no_open_moves()
        if not self.project_id._prepareRemainingMaterialsTransfer():
            raise UserError(_("There are no remaining materials to return."))
        self.project_id.runReverseMaterials()
        self.refresh_checks()

    def action_archive_warehouse(self):
        self.ensure_one()
        self._check_state('new')
        self._archive_warehouse()
        self.refresh_checks()

    def _archive_warehouse(self):
        warehouse = self.warehouse_id
        if not warehouse.active:
            return
        if self._get_stock_quants() or self.project_id._get_site_open_moves():
            raise UserError(_(
                "The site warehouse still has stock or ongoing operations.\n"
                "Consume or return the remaining materials and validate the transfers first."
            ))
        # Odoo archives the operation types, the locations under the warehouse,
        # its own routes and rules; the resupply routes are kept by the supplier.
        # It needs inventory administrator rights, which a construction site
        # administrator does not have.
        warehouse = warehouse.sudo()
        resupply = warehouse.env['stock.route'].search([('supplied_wh_id', '=', warehouse.id)])
        warehouse.action_archive()
        resupply.action_archive()
        self._post_on_project(_("Site warehouse %s archived.", warehouse.display_name))

    # ------------------------------------------------------------------
    # States
    # ------------------------------------------------------------------
    def action_validate(self):
        """Every check must pass or be reviewed, as for a period closing."""
        self.ensure_one()
        self._check_state('new')
        self.refresh_checks()
        failing = self.check_ids.filtered(lambda check: check.result in ('todo', 'anomaly'))
        if failing:
            raise UserError(_(
                "Some checks are not passed, solve them or mark them as reviewed:\n%s",
                "\n".join("- %s" % check.name for check in failing),
            ))
        self.write({
            'state': 'reviewed',
            'reviewed_date': fields.Date.context_today(self),
            'reviewed_by_id': self.env.uid,
        })

    def action_reset(self):
        self._check_state('reviewed')
        self.write({'state': 'new', 'reviewed_date': False, 'reviewed_by_id': False})
        self.refresh_checks()

    def _closing_summary(self):
        labels = dict(self.env['construction.site.closing.check']._fields['result']._description_selection(self.env))
        items = Markup().join(
            Markup("<li>%s: <b>%s</b> %s</li>") % (check.name, labels[check.result], check.message or "")
            for check in self.check_ids
        )
        types = dict(self._fields['closing_type']._description_selection(self.env))
        return Markup("%s<ul>%s</ul>") % (
            _("Construction site closed: %s.", types[self.closing_type]), items,
        )

    def action_close(self):
        """Close the site the way its closing type says: the checks stay frozen."""
        self.ensure_one()
        self._check_state('reviewed')
        self._close_site()
        summary = self._closing_summary()
        self._post_on_project(summary)
        self.message_post(body=summary)
        self.write({
            'state': 'closed',
            'closed_date': fields.Date.context_today(self),
            'closed_by_id': self.env.uid,
        })

    def _close_site(self):
        """What the closing does to the site, by closing type: the extension point for more types."""
        if self.closing_type == 'warranty':
            self._set_project_stage(self.env.ref('construction_site_closing.project_stage_warranty'))
        else:
            self._archive_site()

    def _set_project_stage(self, stage):
        project = self.project_id.sudo()
        self.previous_stage_id = project.stage_id
        project.stage_id = stage

    def _archive_site(self):
        """Archive the warehouse, the project with its tasks and the analytic account."""
        self._archive_warehouse()
        project = self.project_id
        # archiving a project needs project administrator rights, which a
        # construction site administrator does not always have
        project.sudo().action_archive()
        account = project.account_id
        archive_account = self.archive_analytic and account.active and not self.env['project.project'].sudo().search_count(
            [('account_id', '=', account.id)], limit=1,
        )
        if archive_account:
            account.sudo().action_archive()
        self.write({'site_archived': True, 'analytic_archived': archive_account})

    def action_close_definitively(self):
        """End of the warranty (or of another closing type keeping the site): archive the site."""
        self.ensure_one()
        self._check_state('closed')
        if self.site_archived:
            raise UserError(_("The site is already closed definitively."))
        self._archive_site()
        self.message_post(body=_("Construction site closed definitively."))
        self._post_on_project(_("Construction site closed definitively."))

    def action_reopen(self):
        """Undo the closing: the site is as it was before the closing."""
        self.ensure_one()
        self._check_state('closed')
        self._reopen_site()
        self.write({
            'state': 'new',
            'site_archived': False,
            'analytic_archived': False,
            'previous_stage_id': False,
            'reviewed_date': False,
            'reviewed_by_id': False,
            'closed_date': False,
            'closed_by_id': False,
        })
        self._post_on_project(_("Construction site reopened."))
        self.refresh_checks()

    def _reopen_site(self):
        """The project, its tasks, the warehouse, the analytic account and the project stage come back."""
        project = self.project_id.sudo()
        if self.site_archived:
            project.action_unarchive()
            if self.analytic_archived:
                project.account_id.action_unarchive()
            warehouse = self.warehouse_id.sudo().with_context(active_test=False)
            if warehouse and not warehouse.active:
                warehouse.action_unarchive()
                warehouse.env['stock.route'].search(
                    [('supplied_wh_id', '=', warehouse.id)],
                ).action_unarchive()
        if self.previous_stage_id:
            project.stage_id = self.previous_stage_id
