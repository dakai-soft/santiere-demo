# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import clean_context
from odoo.tools import format_amount, format_date
from markupsafe import Markup
from datetime import datetime
import json
import logging

_logger = logging.getLogger(__name__)

class Project(models.Model):
    _inherit = "project.project"
    
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id, string="Currency", store=True, readonly=False)
    currency_history = fields.Json(string="Currency History", default=list)

    currency_history_show = fields.Text(store=False,compute = "_compute_history")

    pricelist_id = fields.Many2one("product.pricelist", compute="_setPriceList", store=True)
    is_construction_site = fields.Boolean("Is Construction Site")
    need_procurement = fields.Boolean(compute="_compute_procurement_need", compute_sudo=True)
    need_consume = fields.Boolean(compute="_compute_consume_need", compute_sudo=True)
    invoice_method = fields.Selection([
        ('consume', "Consummed QTY"),
        ('received', "Received QTY"),
        ('planned', "Planned QTY"),
        ], default="consume")
    
    stock_inform_user_ids = fields.Many2many("res.users", relation="stock_project_inform")
    purchase_inform_user_ids = fields.Many2many("res.users", relation="purchase_project_inform")
    
    procurement_count = fields.Integer(compute="_compute_count_docs", compute_sudo=True)
    analytic_account_id = fields.Many2one(
        "account.analytic.account", related="account_id", store=True,
        string="Analytic Account",
    )
    task_edit_price = fields.Boolean()

    def reset_history(self):
        for s in self:
           s.currency_history = [{
                'currency_id': s.currency_id.id,
                'currency_name': s.currency_id.name,
                'changed_at': datetime.now().isoformat()
            }]

    @api.depends('currency_history')
    def _compute_history(self):
        for s in self:
            s.currency_history_show = json.dumps(s.currency_history, indent=4, sort_keys=True)

    def action_open_change_currency_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Change Project Currency"),
            'res_model': 'project.change.currency.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_project_id': self.id,
                'default_new_currency_id': self.currency_id.id,
            },
        }

    def update_currency(self, new_currency_id=None):
        for s in self:
            s = s.with_context(allow_currency_update=True)
            if new_currency_id and s.currency_id.id != new_currency_id:
                s.currency_id = new_currency_id

    def _apply_currency_change(self, old_currency):
        self.ensure_one()
        current_history = self.currency_history or []
        if not current_history:
            current_history = [{
                'currency_id': old_currency.id,
                'currency_name': old_currency.name,
                'changed_at': self.create_date.isoformat() if self.create_date else datetime.now().isoformat(),
            }]
        current_history.insert(0, {
            'currency_id': self.currency_id.id,
            'currency_name': self.currency_id.name,
            'changed_at': datetime.now().isoformat(),
        })
        self.currency_history = current_history

        # Must run before the conversion below overwrites the costs it reads.
        self._log_currency_change(old_currency)

        for task in self.task_ids:
            # Each call resolves its own rate date via currency.mixin's
            # _conversion_date: the task's own sale order, else the
            # project's, else today.
            task.convert_all_prices()
            task._convert_related_currency_lines()

    def _currency_change_project_totals(self, old_currency, new_currency):
        """Project-level Revenue/Expense totals for a currency change from
        `old_currency` to `new_currency`, each as (before, after,
        rounding_diff) -- summing each contributing
        project.cashflow.budget.line independently vs. converting the
        already-summed total directly, which (being the same underlying
        data either way) can only ever differ by rounding. Shared by the
        change-currency wizard's preview and the currency-change log below.

        `old_currency` must be passed explicitly, not read from
        self.currency_id: by the time _log_currency_change calls this
        (after the project's own currency_id write has already gone
        through), that field already holds the *new* currency."""
        self.ensure_one()
        company = self.company_id
        Currency = self.env['res.currency']
        sale_order_date = self.sale_order_id.date_order
        date = fields.Date.to_date(sale_order_date) if sale_order_date else fields.Date.context_today(self)

        budget_line_type = {'total_planned_revenue': 'income', 'total_planned_expense': 'expense'}
        budget_lines = self.env['project.cashflow.budget.line'].search([
            ('project_id', '=', self.id),
            ('type', 'in', list(budget_line_type.values())),
        ])

        totals = {'date': date}
        for field, line_type in budget_line_type.items():
            before = self[field]
            after = old_currency._convert(before, new_currency, company, date)
            lines = budget_lines.filtered(lambda l, t=line_type: l.type == t)
            # project.cash.flow.report negates expense-line amounts before
            # summing them into "planned" (and the expense total itself is
            # the abs() of that) -- match the same sign here, since budget
            # lines are stored negative for an expense.
            sign = -1 if field == 'total_planned_expense' else 1
            converted_lines = [sign * old_currency._convert(line.amount, new_currency, company, date) for line in lines]
            totals[field] = (before, after, Currency._rounding_diff(converted_lines, after))
        return totals

    def _currency_change_rounding_note(self, amount, currency):
        """Plain-text "(+X rounding)"/"(-X rounding)" for a non-zero
        rounding_diff, or an empty string when there's nothing to flag."""
        if not amount:
            return ""
        sign = "+" if amount > 0 else ""
        return _(" (%(amount)s rounding)") % {'amount': sign + format_amount(self.env, amount, currency)}

    def _log_currency_change(self, old_currency):
        """Log the currency change as a project.update record: the project
        and per-task Revenue/Cost/Profit totals, the exchange rate/date
        used for each, and the pre-conversion cost of every item affected.

        Links the change inside chatter.
        """
        self.ensure_one()
        new_currency = self.currency_id
        company = self.company_id
        Currency = self.env['res.currency']

        project_totals = self._currency_change_project_totals(old_currency, new_currency)
        project_rate = Currency._get_conversion_rate(old_currency, new_currency, company, project_totals['date'])
        project_rows = Markup("").join(
            Markup("<tr><td>%s</td><td class='text-end'>%s</td><td class='text-end'>%s%s</td></tr>") % (
                label,
                format_amount(self.env, before, old_currency),
                format_amount(self.env, after, new_currency),
                self._currency_change_rounding_note(rounding_diff, new_currency),
            )
            for label, (before, after, rounding_diff) in (
                (_("Total Revenue"), project_totals['total_planned_revenue']),
                (_("Total Expense"), project_totals['total_planned_expense']),
            )
        )
        project_block = Markup(
            "<p class='mb-1'><strong>%s</strong> — 1 %s = %s %s (%s)</p>"
            "<table class='table table-sm'>"
                "<colgroup>"
                    "<col style='width:55%%'/>"
                    "<col style='width:20%%'/><col style='width:25%%'/>"
                "</colgroup>"
                "<thead>"
                    "<tr>"
                        "<th>%s</th><th class='text-end'>%s</th><th class='text-end'>%s</th>"
                    "</tr>"
                "</thead>"
            "<tbody>%s</tbody>"
            "</table>"
        ) % (
            _("Project"), old_currency.name, f"{project_rate:.4f}", new_currency.name,
            format_date(self.env, project_totals['date']),
            _("Field"), _("Before"), _("After"),
            project_rows,
        )

        task_blocks = []
        for task in self.task_ids.filtered(lambda t: not t.parent_id):
            task_totals = task._currency_change_task_totals(old_currency, new_currency)
            task_date = task_totals['date']
            task_rate = Currency._get_conversion_rate(old_currency, new_currency, company, task_date)
            # The rate actually applied can be dated earlier than task_date
            # when there's no exact rate for it -- see res.currency's
            # _resolve_conversion_rate_date (res_currency.py).
            actual_task_date = Currency._resolve_conversion_rate_date(old_currency, new_currency, company, task_date)

            field_labels = task.fields_get(['planned_revenue', 'planned_cost'], attributes=['string'])
            revenue_before, revenue_after = task_totals['revenue']
            cost_before, cost_after = task_totals['cost']
            profit_before, profit_after, profit_rounding_diff = task_totals['profit']
            summary_rows = Markup("").join(
                Markup("<tr><td>%s</td><td class='text-end'>%s</td><td class='text-end'>%s%s</td></tr>") % (
                    label,
                    format_amount(self.env, before, old_currency),
                    format_amount(self.env, after, new_currency),
                    self._currency_change_rounding_note(rounding_diff, new_currency),
                )
                for label, before, after, rounding_diff in (
                    (field_labels['planned_revenue']['string'], revenue_before, revenue_after, 0.0),
                    (field_labels['planned_cost']['string'], cost_before, cost_after, 0.0),
                    (_("Planned Profit"), profit_before, profit_after, profit_rounding_diff),
                )
            )
            summary_table = Markup(
                "<table class='table table-sm'>"
                    "<colgroup>"
                        "<col style='width:55%%'/>"
                        "<col style='width:20%%'/><col style='width:25%%'/>"
                    "</colgroup>"
                "<thead>"
                    "<tr>"
                        "<th>%s</th><th class='text-end'>%s</th><th class='text-end'>%s</th>"
                    "</tr>"
                "</thead>"
                "<tbody>%s</tbody>"
                "</table>"
            ) % (_("Field"), _("Before"), _("After"), summary_rows)

            category_tables = []
            for descriptor in task._get_currency_preview_categories():
                rows = []
                for line in task[descriptor['line_field']]:
                    total_cost = line[line._preview_total_cost_field]
                    if not total_cost:
                        continue
                    rows.append(Markup(
                        "<tr>"
                        "<td>%s</td><td class='text-end'>%s</td>"
                        "<td class='text-end'>%s</td><td class='text-end'>%s</td>"
                        "</tr>"
                    ) % (
                        line._preview_item_name(),
                        line[line._preview_qty_field],
                        format_amount(self.env, line[line._preview_unit_cost_field], old_currency),
                        format_amount(self.env, total_cost, old_currency),
                    ))
                if not rows:
                    continue
                category_tables.append(Markup(
                    "<p class='mb-1 mt-2'><strong>%s</strong></p>"
                    "<table class='table table-sm' style='table-layout:fixed;width:100%%'>"
                        "<colgroup>"
                            "<col style='width:40%%'/><col style='width:15%%'/>"
                            "<col style='width:20%%'/><col style='width:25%%'/>"
                        "</colgroup>"
                    "<thead>"
                        "<tr>"
                            "<th>%s</th>"
                            "<th class='text-end'>%s</th>"
                            "<th class='text-end'>%s</th>"
                            "<th class='text-end'>%s</th>"
                        "</tr>"
                    "</thead>"
                    "<tbody>%s</tbody>"
                    "</table>"
                ) % (
                    descriptor['label'],
                    _("Item"), _("Qty"), _("Initial Unit Cost"), _("Initial Total Cost"),
                    Markup("").join(rows),
                ))

            # Skip only a task with nothing at all to report -- no revenue,
            # no cost, no affected items.
            if not category_tables and not revenue_before and not cost_before:
                continue

            date_text = format_date(self.env, task_date)
            if actual_task_date != task_date:
                date_text = _("%(requested)s (rate as of %(actual)s)") % {
                    'requested': date_text,
                    'actual': format_date(self.env, actual_task_date),
                }

            task_blocks.append(Markup(
                "<p class='mb-1'><strong>%s</strong> — 1 %s = %s %s (%s)</p>%s%s"
            ) % (
                task.name, old_currency.name, f"{task_rate:.4f}", new_currency.name,
                date_text,
                summary_table,
                Markup("").join(category_tables),
            ))

        if not task_blocks:
            return

        header_text = _("Currency changed from %(old)s to %(new)s on %(date)s.") % {
            'old': old_currency.name,
            'new': new_currency.name,
            'date': format_date(self.env, fields.Date.context_today(self)),
        }
        description = Markup("<p>%s</p>") % header_text + project_block + Markup("").join(task_blocks)

        update = self.env['project.update'].create({
            'project_id': self.id,
            'name': _("Currency Change: %(old)s → %(new)s") % {
                'old': old_currency.name,
                'new': new_currency.name,
            },
            # Keep current project status
            'status': self.last_update_status if self.last_update_status != 'to_define' else 'on_track',
            'description': description,
        })

        link_sentence = _("Currency change logged: %(link)s") % {'link': update._get_html_link()}
        self.message_post(
            body=Markup(f"<p>{link_sentence}</p>"),
            subject=_("Currency Change"),
            subtype_xmlid='mail.mt_note',
        )

    def _compute_count_docs(self):
        procurement_obj = self.env['project.site.procurement']
        for s in self:
            s.procurement_count = len(procurement_obj.search([('project_id', '=', s.id)]))

    @api.depends('task_ids.need_procurement')
    def _compute_procurement_need(self):
        for project in self:
            project.need_procurement = any(project.task_ids.mapped(lambda x: x.need_procurement))

    @api.depends('task_ids.need_consume')
    def _compute_consume_need(self):
        for project in self:
            project.need_consume = any([task.need_consume for task in project.task_ids])

    @api.depends('partner_id')
    def _setPriceList(self):
        for s in self:
            pl = s.sale_order_id.pricelist_id or s.partner_id.property_product_pricelist or None
            s.pricelist_id = pl and pl.id

    def consumeProducts(self):
        try:
            self.ensure_one()
        except:
            raise UserError(_("Only one project at a time can be randered"))
        for task in self.task_ids:
            task.consumeProducts(force=True)

    def _get_report_base_filename(self, docType):
        dtype = ""
        if docType=='deviz':
            dtype= _("BOQ")
        if docType=='decont':
            dtype= _("Settlement")
        return "-".join([dtype, self.name])

    def runReverseMaterials(self, task_ids=None):
        wh = self.supply_warehouse_id
        route=None
        route = self.env['stock.route'].search([
                ('rule_ids.location_dest_id','child_of', wh.view_location_id.id),
                ('rule_ids.location_src_id','child_of', self.warehouse_id.view_location_id.id),
                ], limit=1)
        if not route:
            raise UserError(_("No route for internal transfer\n project_project/runReverseMaterials"))
        procurements = []
        replenishment = self.env['stock.reference'].create({
            'name': self.name,
            'partner_id': self.user_id.partner_id.id,
        })
        for product_line, qty, location in self._prepareRemainingMaterialsTransfer(task_ids=task_ids):
            proc = product_line.launch_replenishment(qty, replenishment, wh, route=route, planned_date=datetime.now())
            if proc:
                procurements.append(proc)
        self.env['stock.rule'].with_context(clean_context(self.env.context)).run(procurements)
        #TODO: de continuat


    def _prepareRemainingMaterialsTransfer(self, task_ids=None):
        self.ensure_one()
        wh = self.warehouse_id
        consu = self.consume_loc_id
        if not task_ids:
            task_ids = self.task_ids
        task_products = task_ids.mapped("task_product_ids")
        location_ids = self.env['stock.location'].with_context(active_test=False).search(
            [
                ('location_id', 'child_of', wh.view_location_id.id),
                ('usage', '=', 'internal')
                ]
            )
        products = []
        for loc in location_ids:
            if loc==consu:
                continue
            # owner_id=False: only the company's own stock, not goods held for the owner;
            # one line per product, not per task line of that product
            lines = task_products.with_context({'location': loc.id, 'owner_id': False})
            products += [
                (pline[:1], pline[:1].product_id.qty_available, loc)
                for pline in lines.grouped('product_id').values()
                if pline[:1].product_id.qty_available > 0
                ]
        return products

    def get_panel_data(self):
        panel_data = super(Project, self).get_panel_data()
        if not self.env.user.has_groups('project.group_project_user'):
            return panel_data
        if self.is_construction_site:
            panel_data['is_construction_site'] = self.is_construction_site

            purchase_orders = []
            if self.env.user.has_group('purchase.group_purchase_user'):
                if self.is_construction_site:
                    purchase_orders = self.env['project.task.product.purchase'].search(
                        [
                            ('project_id','=',self.id)
                        ]).mapped('purchase_order_line_id.order_id.id')
                else:
                    purchase_orders = self.env['purchase.order.line'].search(
                        [
                            ('account_id', '=', self.account_id.id)
                            ]
                        ).mapped('order_id.id')
            panel_data['purchase_order_ids'] = purchase_orders

            panel_data['profitability_items'] = self._get_profitability_items()
            panel_data['profitability_labels'] = self._get_profitability_labels()

            tasks = self.task_ids.filtered(lambda x: not x.parent_id)
            for task in tasks:
                panel_data['profitability_labels'][task.id] = task.name
                args = ['construction_task', [('id', 'in', task.ids)], task.id]
                panel_data['profitability_items']['revenues']['data'] += [{
                    'id': task.id,
                    'action': {'name': 'action_profitability_items', 'type': 'object', 'args': json.dumps(args)},
                    'invoiced': task.revenue,
                    'sequence':task.id,
                    'to_invoice': task.planned_revenue - task.revenue
                }]
            panel_data['profitability_items']['revenues']['total'] = {
                'invoiced': sum(tasks.mapped('revenue')),
                'to_invoice': sum(tasks.mapped('planned_revenue')) - sum(tasks.mapped('revenue'))
            }

            pickings = self.mapped("task_ids.task_product_ids.stock_receive_ids.picking_id")
            purchases_picking = self.mapped("task_ids.task_product_ids.purchase_line_ids.purchase_order_line_id.order_id.picking_ids")
            transfer_pickings = pickings.filtered(lambda x: x.id not in purchases_picking.ids)

            query_in = self.env['account.move.line']._search([('move_id.move_type', 'in', self.env['account.move'].get_purchase_types())])
            query_in.order = None
            query_in.add_where('analytic_distribution ? %s', [str(self.account_id.id)])
            query_in_string, query_in_param = query_in.select('DISTINCT account_move_line.move_id')
            self._cr.execute(query_in_string, query_in_param)
            account_in_invoices = [line.get('move_id') for line in self._cr.dictfetchall()]

            query_out = self.env['account.move.line']._search([('move_id.move_type', 'in', self.env['account.move'].get_sale_types())])
            query_out.order = None
            query_out.add_where('analytic_distribution ? %s', [str(self.account_id.id)])
            query_out_string, query_out_param = query_out.select('DISTINCT account_move_line.move_id')
            self._cr.execute(query_out_string, query_out_param)
            account_out_invoices = [line.get('move_id') for line in self._cr.dictfetchall()]

            panel_data['invoice_in_ids'] = account_in_invoices
            panel_data['invoice_out_ids'] = account_out_invoices

            account_in_invoices_data = {
                'text': _("Bills"),
                'sequence': 4
            }
            account_out_invoices_data = {
                'text': _("Invoices"),
                'sequence': 4
            }

            for i in range(len(panel_data['buttons'])):
                if panel_data['buttons'][i]['action'] == 'action_open_project_vendor_bills':
                    account_in_invoices_data = {
                        'text': panel_data['buttons'][i]['text'],
                        'sequence': panel_data['buttons'][i]['sequence']
                    }
                    del panel_data['buttons'][i]
                    break

            for i in range(len(panel_data['buttons'])):
                if panel_data['buttons'][i]['action'] == 'action_open_project_invoices':
                    account_out_invoices_data = {
                        'text': panel_data['buttons'][i]['text'],
                        'sequence': panel_data['buttons'][i]['sequence']
                    }
                    del panel_data['buttons'][i]
                    break

            if account_in_invoices:
                panel_data['buttons'] += [{
                    'action': 'action_open_account_in_invoices',
                    'action_type': 'object',
                    'icon': 'pencil-square-o',
                    'number': len(account_in_invoices),
                    'sequence': account_in_invoices_data['text'],
                    'show': True,
                    'text': account_in_invoices_data['text']
                }]

            if account_out_invoices:
                panel_data['buttons'] += [{
                    'action': 'action_open_account_out_invoices',
                    'action_type': 'object',
                    'icon': 'pencil-square-o',
                    'number': len(account_out_invoices),
                    'sequence': account_out_invoices_data['text'],
                    'show': True,
                    'text': account_out_invoices_data['text']
                }]

            if transfer_pickings:
                panel_data['buttons'] += [{
                    'action': 'action_open_construction_picking',
                    'action_type': 'object',
                    'icon': 'truck',
                    'number': len(transfer_pickings),
                    'sequence': 5,
                    'show': True,
                    'text': _("Supply WH Pickings")
                }]
                panel_data['profitability_labels']['construction_picking'] = _("Delivery from Supply WH")
                args = ['construction_picking', [('id', 'in', transfer_pickings.ids)]]
                if len(transfer_pickings) == 1:
                    args.append(transfer_pickings[0].id)
                panel_data['profitability_items']['costs']['data'] += [{
                    'id': 'construction_picking',
                    'action': {'name': 'action_profitability_items', 'type': 'object', 'args': json.dumps(args)},
                    'billed': -sum(transfer_pickings.mapped("move_ids.value")),
                    'sequence':20,
                    'to_bill': 0
                }]
                panel_data['profitability_items']['costs']['total']['billed'] -= sum(transfer_pickings.mapped("move_ids.value"))
        return panel_data

    def action_profitability_items(self, section_name, domain=None, res_id=False):
        if section_name == 'construction_task':
            action = {
                'name': _('Task'),
                'type': 'ir.actions.act_window',
                'res_model': 'project.task',
                'views': [[False, 'form']],
                'res_id': res_id,
                'view_mode': 'form'
            }
            return action

        if section_name == 'construction_picking':
            action = {
                'name': _('Picking Items'),
                'type': 'ir.actions.act_window',
                'res_model': 'stock.picking',
                'views': [[False, 'list'], [False, 'form']],
                'domain': domain,
                'context': {
                    'create': False,
                    'edit': False,
                },
            }
            if res_id:
                action['res_id'] = res_id
                if 'views' in action:
                    action['views'] = [
                        (view_id, view_type)
                        for view_id, view_type in action['views']
                        if view_type == 'form'
                    ] or [False, 'form']
                action['view_mode'] = 'form'
            return action

        return super().action_profitability_items(section_name, domain, res_id)

    def action_open_construction_picking(self):
        pickings = self.mapped("task_ids.task_product_ids.stock_receive_ids.picking_id")
        purchases_picking = self.mapped("task_ids.task_product_ids.purchase_line_ids.purchase_order_line_id.order_id.picking_ids")
        transfer_pickings = pickings.filtered(lambda x: x.id not in purchases_picking.ids)
        action_window = {
            'name': _('Picking Items'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'views': [[False, 'list'], [False, 'form']],
            'domain': [('id', 'in', transfer_pickings.ids)],
            'context': {
                'project_id': self.id,
            }
        }
        if len(transfer_pickings) == 1:
            action_window['views'] = [[False, 'form']]
            action_window['res_id'] = transfer_pickings[0].id
        return action_window

    def action_open_account_in_invoices(self):

        query_in = self.env['account.move.line']._search(
            [('move_id.move_type', 'in', self.env['account.move'].get_purchase_types())])
        query_in.order = None
        query_in.add_where('analytic_distribution ? %s', [str(self.account_id.id)])
        query_in_string, query_in_param = query_in.select('DISTINCT account_move_line.move_id')
        self._cr.execute(query_in_string, query_in_param)
        account_in_invoices = [line.get('move_id') for line in self._cr.dictfetchall()]

        action_window = {
            'name': _('Invoices'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'views': [[False, 'list'], [False, 'form']],
            'domain': [('id', 'in', account_in_invoices)],
            'context': {
                'project_id': self.id,
            }
        }
        if len(account_in_invoices) == 1:
            action_window['views'] = [[False, 'form']]
            action_window['res_id'] = account_in_invoices[0]
        return action_window

    def action_open_account_out_invoices(self):

        query_out = self.env['account.move.line']._search(
            [('move_id.move_type', 'in', self.env['account.move'].get_sale_types())])
        query_out.order = None
        query_out.add_where('analytic_distribution ? %s', [str(self.account_id.id)])
        query_out_string, query_out_param = query_out.select('DISTINCT account_move_line.move_id')
        self._cr.execute(query_out_string, query_out_param)
        account_out_invoices = [line.get('move_id') for line in self._cr.dictfetchall()]

        action_window = {
            'name': _('Bills'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'views': [[False, 'list'], [False, 'form']],
            'domain': [('id', 'in', account_out_invoices)],
            'context': {
                'project_id': self.id,
            }
        }
        if len(account_out_invoices) == 1:
            action_window['views'] = [[False, 'form']]
            action_window['res_id'] = account_out_invoices[0]
        return action_window

    def create_manual_bill(self):
        ctx = self.env.context.copy()
        ctx.update({
            'default_ref': self.partner_id.name,
            'default_move_type': 'in_invoice',
            'default_invoice_origin': self.name,
            'default_invoice_user_id': self.user_id.id,
            'default_currency_id': self.pricelist_id.currency_id.id,
            'default_payment_reference': self.name,
            'default_project_id': self.id,
        })
        return {
            "name": "Create Project Bill",
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "view_mode": "form",
            "target": "current",
            "context": ctx,
        }

    def action_open_procurement(self):
        action = self.env['project.site.procurement'].action_open_procurement([('project_id','=',self.id)])
        return action
    
    def action_open_reports_balance(self):
        self.ensure_one()
        
        return {
            'name': 'Profit Reports',
            'type': 'ir.actions.act_window',
            'res_model': 'project.task.revenu.report',
            'view_mode': 'list,graph,pivot',
            'domain': [('task_id.project_id', '=', self.id)],
            'target': 'current',
        }

    def action_open_reports_material(self):
        action = self.sudo().env.ref('construction_site.project_task_product_report_action').read()[0]
        action.update({'domain':[('project_id','=',self.id)]})
        return action

    def action_open_reports_moves(self):
        self.ensure_one()

        return {
            'name': 'Transfers',
            'type': 'ir.actions.act_window',
            'res_model': 'stock.move',
            'view_mode': 'list,form',
            'domain': [('task_id.project_id', '=', self.id)],
            'target': 'current',
        }
    
    def action_open_reports(self):
        pass

    def action_open_decont(self):
        self.ensure_one()

        return {
            'name': 'Settlement',
            'type': 'ir.actions.act_window',
            'res_model': 'project.site.invoice',
            'view_mode': 'list',
            'domain': [('task_id.project_id', '=', self.id)],
            'target': 'current',
        }
    
    def _destroy_any_managing_task(self):
        taskModel = self.env['project.task']
        taskModel.search([('project_id','in',self.ids),]).write({
            'site_management': False,
            'planned_extra_cost': 0,
            })
        
    
    def _create_site_management_task(self):
        taskModel = self.env['project.task']
        stageModel = self.env['project.task.type']
        for s in self:
            company = s.company_id or self.env.company
            if not company.main_task_create:
                continue
            stage = stageModel.search([('project_ids','in',[s.id])], limit=1, order='sequence ASC')
            taskmanagement = taskModel.search([('project_id', '=', s.id), ('site_management','=',True)])
           
            if not taskmanagement:
                taskModel.create({
                    # 'name': _("Construction Management"),
                    'name': company.main_task_name,
                    'site_management': True,
                    'project_id': s.id,
                    'stage_id': stage and stage.id or None,
                    'sale_line_id': None,
                    })
    
    @api.model_create_multi
    def create(self, vals_list):
        res = super(Project, self).create(vals_list)

        for project, val in zip(res, vals_list):
            if 'currency_id' in val:
                continue
            sale_line = self.env['sale.order.line'].browse(val.get('sale_line_id'))
            currency = (sale_line.order_id.pricelist_id or project.pricelist_id).currency_id
            if currency and currency != project.currency_id:
                # Correcting the just-created default before the project has
                # any tasks or history yet -- not a real currency switch, so
                # skip logging/conversion (create()'s own history seed right
                # below replaces whatever this would log anyway), and allow
                # it past the write() guard below.
                project.with_context(
                    allow_currency_update=True, skip_currency_conversion=True
                ).currency_id = currency.id

        for s in res.filtered(lambda x: x.is_construction_site):
            s._create_site_management_task()

        for s in res:
           s.currency_history = [{
                'currency_id': s.currency_id.id,
                'currency_name': s.currency_id.name,
                'changed_at': datetime.now().isoformat()
            }]
        return res
    
    def write(self, value):
        if 'currency_id' in value and not self.env.context.get('allow_currency_update'):
            raise UserError(_(
                "The project currency can only be changed through the "
                "'Change Currency' action, not by editing the field directly."
            ))

        track_currency = 'currency_id' in value and not self.env.context.get('skip_currency_conversion')
        old_currency_by_id = {s.id: s.currency_id for s in self} if track_currency else {}

        res = super(Project, self).write(value)

        if value.get('is_construction_site'):
            for s in self.filtered(lambda x: x.is_construction_site):
                s._create_site_management_task()
        if value.get('is_construction_site', None) == False:
            self._destroy_any_managing_task()

        for s in self:
            old_currency = old_currency_by_id.get(s.id)
            if old_currency and s.currency_id != old_currency:
                s._apply_currency_change(old_currency)
        return res