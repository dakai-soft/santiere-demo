# Copyright 2023 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.misc import clean_context
import logging

class Task(models.Model):
    _name = "project.task"
    _inherit = ["project.task","currency.mixin"]
    _order = "priority desc, sequence, id desc"

    _price_fields = ["revenue", "planned_revenue", "planned_extra_cost"]
    # revenue is realized (already invoiced), planned_revenue/planned_extra_cost
    # are estimates -- see currency.mixin._effective_price_fields.
    _effective_price_fields = ["revenue"]

    @property
    def _effective_conversion_date(self):
        """revenue is realized: rate it at the date of the invoice income
        line(s) it is actually made of (mirrors __getRealRevenu), not at
        the date the currency was switched."""
        income_lines = self.account_move_line_ids.filtered(
            lambda l: l.account_id.account_type == 'income' and l.move_id.state == 'posted'
        )
        if income_lines:
            return max(income_lines.mapped('date'))
        return super()._effective_conversion_date

    def _convert_related_currency_lines(self):
        # Extension point: optional modules should override this to also convert their own currency.mixin lines on the task.
        for product in self.task_product_ids:
            product.convert_all_prices()

    def _currency_change_task_totals(self, old_currency, new_currency):
        """Revenue/cost/profit for a currency change from `old_currency` to
        `new_currency`, each as (before, after); profit's also comes with a
        rounding_diff -- converting revenue and cost separately then
        summing them can round differently than converting their
        already-summed total directly. Shared by the change-currency
        wizard's preview and the currency-change log on project.project
        (_log_currency_change).

        `old_currency` must be passed explicitly, not read from
        self.currency_id: that field is related to project_id.currency_id,
        so by the time _log_currency_change calls this (after the project's
        own currency_id write has already gone through), it already holds
        the *new* currency, not the one being converted from."""
        self.ensure_one()
        company = self.project_id.company_id
        date = self._conversion_date
        revenue_after = old_currency._convert(self.planned_revenue, new_currency, company, date)
        cost_after = old_currency._convert(self.planned_cost, new_currency, company, date)
        profit_before = self.planned_revenue + self.planned_cost
        direct_profit = old_currency._convert(profit_before, new_currency, company, date)
        rounding_diff = self.env['res.currency']._rounding_diff([revenue_after, cost_after], direct_profit)
        return {
            'date': date,
            'revenue': (self.planned_revenue, revenue_after),
            'cost': (self.planned_cost, cost_after),
            'profit': (profit_before, revenue_after + cost_after, rounding_diff),
        }

    def _get_currency_preview_categories(self):
        # Extension point: optional modules should override this to also
        # summarize their own cost lines in the currency-change preview
        # (project.change.currency.wizard.action_preview). line_field is
        # this task's one2many to the comodel; the comodel itself carries
        # the qty/unit-cost/total-cost field names and display label via
        # currency.mixin's _preview_* attributes/method.
        self.ensure_one()
        return [{
            'category': 'product',
            'label': _("Product"),
            'line_field': 'task_product_ids',
        }]

    is_construction_site = fields.Boolean(
        related="project_id.is_construction_site", store=True
    )
    # indicatori pentru butoane: cu sudo, ca sarcina sa se deschida si fara
    # drepturi de stoc, achizitii sau vanzari
    need_procurement = fields.Boolean(compute="_compute_procurement_need", compute_sudo=True)
    need_consume = fields.Boolean(compute="_compute_consume_need", compute_sudo=True)
    need_invoice = fields.Boolean(compute="_compute_consume_need", compute_sudo=True)

    task_product_ids = fields.One2many(
        "project.task.product", "task_id", string="Products", copy=False,
    )
    # Model links
    purchase_order_line_ids = fields.One2many(
        "purchase.order.line", "task_id", string="Purchase Order Lines"
    )
    stock_move_ids = fields.One2many("stock.move", "task_id", string="Stock Moves")
    account_move_line_ids = fields.One2many(
        "account.move.line", "task_id", string="Move Lines"
    )

    currency_id = fields.Many2one("res.currency", related="project_id.currency_id", store=True)
    company_currency_id = fields.Many2one("res.currency", compute="_compute_company_currency_id", store=True)

    cost_increment = fields.Float(default=0.0)
    material_planned_cost = fields.Monetary(
        compute="_compute_material_cost", string="Planned Material Cost", store=True
    )
    material_cost = fields.Monetary(
        compute="_compute_material_cost", string="Material Cost", store=True
    )
    extra_cost = fields.Monetary(
        compute="_compute_extra_cost",
        string="Extra Cost",
        store=True
        # Facturi furnizor fara purchase order
    )
    task_cost = fields.Monetary(
        compute="_compute_total_cost", string="Task Cost", store=True
    )
    cost = fields.Monetary(
        compute="_compute_total_cost", string="Total Cost", store=True
    )
    task_planned_cost = fields.Monetary(
        compute="_compute_total_cost", string="Task Planned Cost", store=True
    )
    planned_cost = fields.Monetary(
        compute="_compute_total_cost", string="Planned Cost", store=True
    )
    total_sale_price_consummed = fields.Monetary(compute="_computeTotalSale")

    planned_revenue = fields.Monetary(compute="_compute_distribute_revenu", string="Task Subtotal Value", store=True)
    revenue = fields.Monetary(compute="_compute_distribute_revenu", string="Revenue", store=True)
    profit = fields.Monetary(compute="_compute_profit", string="Profit", store=True)

    # Company-currency (e.g. RON) figures: the same amounts converted to the
    # company currency so the global profitability report can be aggregated
    # across projects that use different currencies.
    material_planned_cost_company = fields.Monetary(compute="_compute_material_cost", currency_field="company_currency_id", store=True)
    material_cost_company = fields.Monetary(compute="_compute_material_cost", currency_field="company_currency_id", store=True)
    extra_cost_company = fields.Monetary(compute="_compute_extra_cost", currency_field="company_currency_id", store=True)
    task_cost_company = fields.Monetary(compute="_compute_total_cost", currency_field="company_currency_id", store=True)
    cost_company = fields.Monetary(compute="_compute_total_cost", currency_field="company_currency_id", store=True)
    task_planned_cost_company = fields.Monetary(compute="_compute_total_cost", currency_field="company_currency_id", store=True)
    planned_cost_company = fields.Monetary(compute="_compute_total_cost", currency_field="company_currency_id", store=True)
    planned_revenue_company = fields.Monetary(compute="_compute_distribute_revenu", currency_field="company_currency_id", store=True)
    revenue_company = fields.Monetary(compute="_compute_distribute_revenu", currency_field="company_currency_id", store=True)
    profit_company = fields.Monetary(compute="_compute_profit", currency_field="company_currency_id", store=True)

    #Procurement
    procurement_count = fields.Integer(compute="_compute_count_docs", compute_sudo=True)
    delivery_count = fields.Integer(compute="_compute_count_docs", compute_sudo=True)
    purchase_count = fields.Integer(compute="_purchase_count", compute_sudo=True)
    invoice_count = fields.Integer(compute="_invoice_count", compute_sudo=True)

    warehouse_id = fields.Many2one("stock.warehouse", "Warehouse", related="project_id.warehouse_id")
    location_id = fields.Many2one('stock.location', string="Task Location")
    current_location_id = fields.Many2one('stock.location', compute="_compute_current_location")
    
    site_management = fields.Boolean()
    planned_extra_cost = fields.Monetary()
    planned_extra_cost_company = fields.Monetary(
        compute="_compute_planned_extra_cost_company", store=True, currency_field="company_currency_id",
        string="Planned Extra Cost (Company)")

    product_ok = fields.Boolean("Products")
    profitability_ok = fields.Boolean("Profitability")


    def convert_company(self, price, from_currency, date=None):
        """Convert ``price`` (in ``from_currency`` at ``date``) to the company
        currency, used to express every task figure in one reporting currency."""
        date = date or fields.Date.today()
        company = self.company_id or self.env.company
        target = company.currency_id
        if from_currency and from_currency != target:
            return from_currency._convert(price, target, company, date)
        return price

    def _compute_current_location(self):
        for s in self:
            s.current_location_id = s.get_current_location()

    def _compute_count_docs(self):
        stock_move_obj = self.env['stock.move']
        procurement_obj = self.env['project.site.procurement']
        for s in self:
            s.delivery_count = len(stock_move_obj.search([('task_id', '=', s.id)]).mapped('picking_id'))
            s.procurement_count = len(procurement_obj.search([('task_id', '=', s.id)]))
            
    def __getParentRevenu(self, planned=False):
        if planned:
            return (self.parent_id or self).planned_revenue
        return (self.parent_id or self).revenu
            
    def __cost_factor(self, planned=False):
        if planned:
            parent_cost = self.planned_cost
            if self.parent_id:
                parent_cost = sum(self.parent_id.child_ids.mapped("planned_cost"))
            current_cost = self.planned_cost
        else:
            parent_cost = self.cost
            if self.parent_id:
                parent_cost = sum(self.parent_id.child_ids.mapped("cost"))
            current_cost = self.cost
        if not parent_cost:
            return 1
        return abs(current_cost)/abs(parent_cost)
    
    def __getRealRevenu(self):
        if self.parent_id:
            return self.parent_id.revenue
        revenue = 0
        for aml in self.account_move_line_ids.filtered(lambda x: x.account_id.account_type == 'income' and x.move_id.state == 'posted'):
            revenue += self.convert_price(aml._construction_site_revenue(), aml.currency_id, aml.date)
        return revenue
        
    
    def __getPlannedRevenu(self):
        if self.parent_id:
            return self.parent_id.planned_revenue
        price_revenu = self.planned_revenue
        sol = self.sale_line_id
        if sol:
            price_revenu = self.convert_price(sol.price_subtotal, sol.currency_id, sol.create_date)
        return price_revenu

    def __getRealRevenuCompany(self):
        if self.parent_id:
            return self.parent_id.revenue_company
        revenue = 0
        for aml in self.account_move_line_ids.filtered(lambda x: x.account_id.account_type == 'income' and x.move_id.state == 'posted'):
            revenue += self.convert_company(aml._construction_site_revenue(), aml.currency_id, aml.date)
        return revenue

    def __getPlannedRevenuCompany(self):
        if self.parent_id:
            return self.parent_id.planned_revenue_company
        price_revenu = self.planned_revenue_company
        sol = self.sale_line_id
        if sol:
            price_revenu = self.convert_company(sol.price_subtotal, sol.currency_id, sol.create_date)
        return price_revenu
            
    @api.depends("company_id.currency_id")
    def _compute_company_currency_id(self):
        """A site without a company reports in the current company's currency."""
        for task in self:
            task.company_currency_id = (task.company_id or self.env.company).currency_id

    @api.depends('parent_id.child_ids', 'parent_id.revenue', 'planned_revenue', 'parent_id.planned_revenue', 'cost', 'planned_cost', 'account_move_line_ids','account_move_line_ids.move_id.state')
    def _compute_distribute_revenu(self):
        for s in self:
            cost_factor = s.__cost_factor()
            planned_cost_factor = s.__cost_factor(planned=True)
            revenue = cost_factor and s.__getRealRevenu()*cost_factor or 0
            planned_revenue = planned_cost_factor and s.__getPlannedRevenu() * planned_cost_factor or 0
            s.revenue = revenue
            s.planned_revenue = planned_revenue
            # cost_factor is a ratio (currency-agnostic) so it applies to the
            # company-currency revenue as well.
            s.revenue_company = cost_factor and s.__getRealRevenuCompany() * cost_factor or 0
            s.planned_revenue_company = planned_cost_factor and s.__getPlannedRevenuCompany() * planned_cost_factor or 0

            # Price conversion 
            # from_currency = self.env['res.currency'].browse(s.project_id.currency_history[1]['currency_id'])
            # s.revenue = s.convert_price(s.revenue, from_currency ,s.project_id.sale_order_id.date_order)
            # s.planned_revenue = s.convert_price(s.planned_revenue, from_currency ,s.project_id.sale_order_id.date_order)
            # s.revenue_company = s.convert_price(s.revenue_company, from_currency ,s.project_id.sale_order_id.date_order)
            # s.planned_revenue_company = s.convert_price(s.planned_revenue_company, from_currency ,s.project_id.sale_order_id.date_order)
            
    # @api.depends('child_ids', 'extra_cost','material_cost','extra_cost') #add planned & current cost on task + child_task
    # def _compute_unify_cost(self):
    #     for s in self:
    #         s.planned_cost = sum(s.child_ids.mapped("planned_cost")) + s.material_cost()
    #         s.cost = sum(s.child_ids.mapped("cost")) + s.material_cost + s.extra_cost

    def _purchase_count(self):
        for s in self:
            s.purchase_count = len(s.purchase_order_line_ids.mapped('order_id'))

    def _invoice_count(self):
        for s in self:
            s.invoice_count = len(s.account_move_line_ids.mapped('move_id'))

    def _compute_planned_consumed_materials(self):
        material_planned_cost = material_cost = 0
        material_planned_cost_company = material_cost_company = 0
        # TODO: De verificat daca trebuie sa vina si costurile dupa copii
        for product in self.task_product_ids:
            material_planned_cost += product.material_planned_cost
            material_cost += product.material_cost
            material_planned_cost_company += product.material_planned_cost_company
            material_cost_company += product.material_cost_company
        return (material_planned_cost, material_cost,
                material_planned_cost_company, material_cost_company)


    @api.depends("task_product_ids.material_cost", "task_product_ids.material_cost_company",
                 "task_product_ids.material_planned_cost", "task_product_ids.material_planned_cost_company")
    def _compute_material_cost(self):
        for task in self:
            (material_planned_cost, material_cost,
             material_planned_cost_company, material_cost_company) = task._compute_planned_consumed_materials()
            task.material_planned_cost = material_planned_cost
            task.material_cost = material_cost
            task.material_planned_cost_company = material_planned_cost_company
            task.material_cost_company = material_cost_company

    @api.depends("planned_extra_cost", "currency_id")
    def _compute_planned_extra_cost_company(self):
        for task in self:
            task.planned_extra_cost_company = task.convert_company(
                task.planned_extra_cost, task.currency_id, task.create_date)

    @api.depends("account_move_line_ids", "account_move_line_ids.debit",
                 "account_move_line_ids.move_id.state", "child_ids.extra_cost",
                 "child_ids.extra_cost_company","currency_id")
    def _compute_extra_cost(self):
        for task in self:
            extra_cost = 0
            extra_cost_company = 0
            for subtask in task.child_ids:
                extra_cost += subtask.extra_cost
                extra_cost_company += subtask.extra_cost_company
            for aml in task.account_move_line_ids:
                if aml.move_id.move_type in ("in_invoice", "in_refund", "in_receipt") and aml.tax_base_amount == 0 and aml.product_id.id not in task.task_product_ids.mapped('product_id').ids:
                    # aml.debit is in the company currency; convert it to the
                    # task/project currency so costs are not mixed (e.g. a RON
                    # vendor bill must not land as-is in an EUR project).
                    extra_cost -= task.convert_price(aml.debit, aml.company_currency_id, aml.date)
                    extra_cost_company -= task.convert_company(aml.debit, aml.company_currency_id, aml.date)
            task.extra_cost = extra_cost
            task.extra_cost_company = extra_cost_company

    def _sumCost(self):
        return self.material_cost + self.extra_cost

    def _sumPlannedCost(self):
        planned_cost = sum(self.mapped("material_planned_cost"))
        return planned_cost + self.planned_extra_cost

    def _sumCost_company(self):
        """Company-currency counterpart of ``_sumCost``. Each cost module
        (employee/equipment/transport/subcontracting) extends it via super()."""
        return self.material_cost_company + self.extra_cost_company

    def _sumPlannedCost_company(self):
        planned_cost = sum(self.mapped("material_planned_cost_company"))
        return planned_cost + self.convert_company(self.planned_extra_cost, self.currency_id, self.create_date)

    def _incrementCostTask(self):
        # internal recompute trigger, not a change of the task: no task write rights needed
        for s in self.sudo():
            s.cost_increment += 0.0001
            if s.parent_id:
                s.parent_id._incrementCostTask()

        #if tasks:
        #    for task in tasks:
        #        task.cost_increment += 0.0001
        #else:


    @api.depends('material_planned_cost', 'material_planned_cost_company',
                 'child_ids', 'child_ids.cost', 'child_ids.planned_cost',
                 'child_ids.cost_company', 'child_ids.planned_cost_company', 'cost_increment',
                 'planned_extra_cost')
    def _compute_total_cost(self):
        for task in self:

            task_planned_cost = task._sumPlannedCost()
            task.task_planned_cost = task_planned_cost

            task_cost = task._sumCost()
            task.task_cost = task_cost
            planned_cost = task_planned_cost
            cost = task_cost

            # TODO: De verificat daca trebuie sa vina si costurile dupa copii
            planned_cost += sum(task.child_ids.mapped("planned_cost"))
            cost += sum(task.child_ids.mapped("cost"))

            task.cost = cost
            task.planned_cost = planned_cost

            # Company-currency roll-up (mirrors the project-currency one).
            task_cost_company = task._sumCost_company()
            task.task_cost_company = task_cost_company
            task_planned_cost_company = task._sumPlannedCost_company()
            task.task_planned_cost_company = task_planned_cost_company
            task.cost_company = task_cost_company + sum(task.child_ids.mapped("cost_company"))
            task.planned_cost_company = task_planned_cost_company + sum(task.child_ids.mapped("planned_cost_company"))

            # Currency conversion
            # from_currency = self.env['res.currency'].browse(task.project_id.currency_history[1]['currency_id'])
            # task.cost = task.convert_price(task.cost, from_currency ,task.project_id.sale_order_id.date_order)
            # task.planned_cost = task.convert_price(task.planned_cost, from_currency ,task.project_id.sale_order_id.date_order)
            # task.task_cost_company = task.convert_price(task.task_cost_company, from_currency ,task.project_id.sale_order_id.date_order)
            # task.task_planned_cost_company = task.convert_price(task.task_planned_cost_company, from_currency ,task.project_id.sale_order_id.date_order)
            # task.cost_company = task.convert_price(task.cost_company, from_currency ,task.project_id.sale_order_id.date_order)
            # task.planned_cost_company = task.convert_price(task.planned_cost_company, from_currency ,task.project_id.sale_order_id.date_order)

    def _sumSalePrices(self, dType=None):
        if dType=='planned':
            return sum(self.task_product_ids.mapped('material_planned_cost'))
        elif dType=='reported':
            return sum(self.task_product_ids.mapped('price_total_received'))
        elif dType=='consummed':
            return sum(self.task_product_ids.mapped('price_total_consummed'))
        return 0

    def _computeTotalSale(self):
        for s in self:
            #s.total_sale_price_planned = s._sumSalePrices('planned')
            #s.total_sale_price_received = s._sumSalePrices('reported')
            s.total_sale_price_consummed = s._sumSalePrices('consummed')

    @api.depends("cost", "revenue", "cost_company", "revenue_company")
    def _compute_profit(self):
        for task in self:
            profit = 0
            # TODO: de verificat logica de profit
            # for subtask in task.child_ids:
            #     profit += subtask.profit
            profit += task.revenue + task.cost
            task.profit = profit
            task.profit_company = task.revenue_company + task.cost_company

    @api.depends('task_product_ids', 'task_product_ids.requested_qty')
    def _compute_procurement_need(self):
        def compare(line):
            requested_qty = max(line.planned_qty, line.requested_qty)
            qty = requested_qty - line.received_qty - line.product_qty_in_progress
            # if line.product_id:
            #     requested_qty = line.requested_qty or line.planned_qty
            #     if line.received_qty > 0:
            #         qty = requested_qty - line.received_qty
            #     elif requested_qty>0:
            #         qty = requested_qty
            return qty

        for task in self:
            if task.project_id.is_construction_site:
                task.need_procurement = sum(
                    task.task_product_ids.with_context(
                        warehouse=task.project_id.warehouse_id.ids
                        ).mapped(
                            lambda x: compare(x))
                        ) > 0
            else:
                task.need_procurement = False

    def _compute_consume_need(self):
        for task in self:
            location_id = task.current_location_id
            s = 0
            for i in task.task_product_ids:
                s += i.received_qty - i.consumed_qty
            task.need_consume = s > 0
            list_picking_inv = [p.state == 'done' for p in task.task_product_ids.moveAchieved().mapped("picking_id")]
            task.need_invoice = any(list_picking_inv)

    #TODO: delete.
    def _get_report_base_filename(self, docType):
        dtype = ""
        if docType=='deviz':
            dtype= _("BOQ")
        elif docType=='decont':
            dtype= _("Settlement")
        return "-".join([dtype, self.name])

    #============ Separam functiile private de functiile publice.
    def consumeProducts(self, force=False):
        for task in self:
            consume_loc = task.project_id.consume_loc_id
            rule = self.env['stock.rule'].search([
                ('location_dest_id','=',consume_loc.id),
                ('location_src_id','child_of', task.project_id.warehouse_id.lot_stock_id.id),
                #('picking_type_id','=',task.project_id.warehouse_id.l10n_ro_consume_type_id.id)
                ], limit=1)
            rute_id = rule and rule.route_id or None
            if not rute_id:
                raise UserError(_("No route Consume [project_task/consumeProducts]"))
            #migrare16 - aici am inlocuit user_id dupa task cu manager proiect
            replenishment = self.env['stock.reference'].create({
                    'name': f"{task.project_id.name} / {task.name}",   
                    'partner_id': task.project_id.user_id.partner_id.id,
                    'task_id': task.id
                })
            proc = []
            for pline in task.task_product_ids:
                rest = pline.received_qty - pline.consumed_qty
                qty = force and rest or min([pline.tmp_consume, rest])
                proc.append(pline.launch_replenishment(qty, replenishment, route=rute_id, location=consume_loc))
                pline.tmp_consume = 0
            self.env['stock.rule'].with_context(clean_context(self.env.context)).run(proc)

    def get_current_location(self):
        if self.location_id:
            return self.location_id.id
        if self.parent_id:
            return self.parent_id.get_current_location()
        return self.project_id.warehouse_id.lot_stock_id.id

    def action_view_delivery(self):
        pickings = self.env['stock.move'].search([('task_id', '=', self.id)]).mapped('picking_id')
        action = self.env["ir.actions.actions"]._for_xml_id("stock.action_picking_tree_all")

        if len(pickings) > 1:
            action['domain'] = [('id', 'in', pickings.ids)]
        elif pickings:
            form_view = [(self.env.ref('stock.view_picking_form').id, 'form')]
            if 'views' in action:
                action['views'] = form_view + [(state, view) for state, view in action['views'] if view != 'form']
            else:
                action['views'] = form_view
            action['res_id'] = pickings.id
        # Prepare the context.
        picking_id = pickings.filtered(lambda l: l.picking_type_id.code == 'outgoing')
        if picking_id:
            picking_id = picking_id[0]
        else:
            picking_id = pickings[0]
        action['context'] = dict(self._context, default_partner_id=self.partner_id.id,
                                 default_picking_type_id=picking_id.picking_type_id.id, default_origin=self.name)
        return action

    def action_view_purchases(self):
        purchases = self.purchase_order_line_ids.mapped('order_id')
        action = self.env["ir.actions.actions"]._for_xml_id("purchase.purchase_rfq")
        if len(purchases) > 1:
            action['domain'] = [('id', 'in', purchases.ids)]
        elif purchases:
            form_view = [(self.env.ref('purchase.purchase_order_form').id, 'form')]
            if 'views' in action:
                action['views'] = form_view + [(state, view) for state, view in action['views'] if view != 'form']
            else:
                action['views'] = form_view
            action['res_id'] = purchases.id
        return action

    def create_manual_bill(self):
        ctx = self.env.context.copy()
        ctx.update({
            'default_ref': self.project_id.partner_id.name,
            'default_move_type': 'in_invoice',
            'default_invoice_origin': self.name,
            'default_invoice_user_id': self.project_id.user_id.id,
            'default_currency_id': self.project_id.pricelist_id.currency_id.id,
            'default_payment_reference': self.project_id.name,
            'default_project_id': self.project_id.id,
            'default_task_id': self.id,
        })
        return {
            "name": "Create Project Bill",
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "view_mode": "form",
            "target": "current",
            "context": ctx,
        }
        

    def _planned_day(self):
        """Ziua în care se planifică resursele fără dată proprie: începutul
        planificat, altfel termenul. Data UTC, ca la mutarea materialelor
        (``write`` → ``_move_planned_date``), deci aceeași pentru orice
        utilizator; ``None`` fără nicio dată."""
        return fields.Date.to_date(self.planned_date_begin or self.date_deadline)

    def write(self, vals):
        memo_task_dates = {s.id: s.planned_date_begin.strftime('%Y-%m-%d') for s in self if s.planned_date_begin}
        res = super().write(vals)
        task_dates = [s.planned_date_begin.strftime('%Y-%m-%d') == memo_task_dates.get(s.id, None) for s in self if s.planned_date_begin]
        if res and vals.get('planned_date_begin', None) and task_dates:
            self.mapped("task_product_ids")._move_planned_date(vals.get('planned_date_begin'))
        return res
    
    def action_open_procurement(self):
        action = self.env['project.site.procurement'].action_open_procurement([('task_id','=',self.id)])
        return action
    
    def action_open_reports_balance(self):
        self.ensure_one()
        
        return {
            'name': 'Profit Reports',
            'type': 'ir.actions.act_window',
            'res_model': 'project.task.revenu.report',
            'view_mode': 'list,graph,pivot',
            'domain': [('task_id', '=', self.id)],
            'target': 'current',
        }

    def action_open_reports_material(self):
        action = self.sudo().env.ref('construction_site.project_task_product_report_action').read()[0]
        action.update({'domain':[('task_id','=',self.id)]})
        return action

    def action_open_reports_moves(self):
        self.ensure_one()

        return {
            'name': 'Transfers',
            'type': 'ir.actions.act_window',
            'res_model': 'stock.move',
            'view_mode': 'list,form',
            'domain': [('task_id', '=', self.id)],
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
            'domain': [('task_id', '=', self.id)],
            'target': 'current',
        }