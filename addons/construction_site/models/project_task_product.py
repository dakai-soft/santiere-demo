# Copyright 2023 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.misc import clean_context
from odoo.tools import get_lang
import logging
from datetime import datetime

_logger = logging.getLogger(__name__)

class ProjectTaskProduct(models.Model):
    _inherit = ["portal.mixin", "mail.thread.cc", "mail.activity.mixin", "rating.mixin", "currency.mixin",
                "project.task.cashflow.mixin"]
    _name = "project.task.product"
    _description = "Plan products on tasks"
    _rec_name = "product_id"
    _order = "sequence,id"

    # unit_cost_override feeds planned_cost_unit's compute as a raw per-task
    # negotiated price (see _compute_planned_cost_unit): it must be converted
    # too, or a stale old-currency value corrupts planned_cost_unit the next
    # time that compute reruns (e.g. task_edit_price is toggled).
    _price_fields = ["planned_cost_unit", "unit_cost_override"]
    _cashflow_category = "material"
    _cashflow_link_field = "task_product_id"
    _cashflow_amount_field = "material_planned_cost"

    ord = fields.Integer(compute="_genOrd")
    sequence = fields.Integer()
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company.id, index=True)
    task_id = fields.Many2one("project.task", _("Task"), required=True, ondelete="cascade")
    currency_id = fields.Many2one("res.currency", related="project_id.currency_id")
    project_id = fields.Many2one("project.project", "Project", related="task_id.project_id")
    partner_id = fields.Many2one("res.partner", string=_("Customer"), related="project_id.partner_id")
    commercial_partner_id = fields.Many2one(related="task_id.partner_id")
    product_id = fields.Many2one("product.product", string=_("Product"), copy=False, required=True)
    
    category_id = fields.Many2one("product.category", "Product Category", related="product_id.categ_id")
    change_planned_cost = fields.Boolean(related="category_id.change_planned_cost")
    
    uom_id = fields.Many2one("uom.uom", string="Uom", related="product_id.uom_id", store=True)
    purchase_line_ids = fields.One2many("project.task.product.purchase", "task_product_id", string=_("Purchase Order line"))
    stock_move_ids = fields.Many2many(comodel_name="stock.move",
                                        relation="stock_move_task_product_rel",
                                        column1="task_product_id",
                                        column2="move_id",
                                        string=_("Stock Move"))

    stock_receive_ids = fields.Many2many(
        comodel_name="stock.move", compute="_compute_moves",
        relation="stock_move_task_product_rel_receive",
        column1="task_product_id",
        column2="move_id",
        store=True
        )
    stock_consume_ids = fields.Many2many(
        comodel_name="stock.move", compute="_compute_moves",
        relation="stock_move_task_product_rel_consume",
        column1="task_product_id",
        column2="move_id",
        store=True
        )
    stock_outer_ids = fields.Many2many(
        comodel_name="stock.move", compute="_compute_moves",
        relation="stock_move_task_product_rel_outer",
        column1="task_product_id",
        column2="move_id",
        store=True
        )

    account_move_line_ids = fields.One2many("account.move.line", "task_product_id")
    synthetic_account_move_line_ids = fields.Many2many(
        comodel_name="account.move.line",
        relation="project_task_account_line_synthetic",
        column1="project_task_product_id",
        column2="account_move_line_id",
        )

    planned_qty = fields.Float(string=_("Planned Qty"), copy=False,)
    planned_date = fields.Date(string=_("Planned Receive Date"))

    procurment_product_line_ids = fields.One2many('project.site.procurement.product', "task_product_id")

    requested_state = fields.Selection([
        ('hipo_request', 'In plan'),
        ('fix_request', 'Fit plan'),
        ('hiper_request', 'Above plan'),
        ('no_plan', 'Non planned'),
        ], string=_("Requested State"), compute="_compute_requested_state")
    requested_qty = fields.Float(string=_("Requested Qty"), compute="_compute_requested_qty", store=True)

    purchase_qty = fields.Float(
        string=_("Ordered Quantity"), compute="_compute_in_quantities", store=True
    )
    billed_qty = fields.Float(
        string=_("Billed Quantity"), compute="_compute_in_quantities", store=True
    )
    received_qty = fields.Float(
        string=_("Received Quantity"), compute="_compute_in_quantities", store=True
    )
    purchase_qty_in_progress = fields.Float(string=("Purchase Qty"), compute="_get_quantity_in_progress")
    product_qty_in_progress = fields.Float(string=("Progress Qty"), compute="_get_quantity_in_progress")

    consumed_qty = fields.Float(
        string=_("Consumed Quantity"), compute="_compute_out_quantities", store=True
    )
    tmp_consume = fields.Float()
    to_invoice_qty = fields.Float(string=_("To Invoice Quantity"), compute="_compute_inv_quantities")
    invoiced_qty = fields.Float(
        string=_("Invoiced Quantity"), compute="_compute_inv_quantities"
    )

    pricelist_id = fields.Many2one("product.pricelist", related="task_id.project_id.pricelist_id")

    material_planned_cost = fields.Float(
        compute="_compute_material_planned_cost", string=_("Planned Cost"), store=True,
        # The form already offers this for editing when the project plans prices
        # per task (readonly="not task_edit_price"), and the compute below
        # deliberately assigns nothing in that case so a typed value survives.
        # Without readonly=False the ORM still treats it as a readonly computed
        # field: the view attribute is ignored, and create()/write() do not
        # protect the value, so what the user -- or an import -- writes is
        # recomputed away. Same reasoning as
        # project.task.subcontracting.planned_cost.
        readonly=False,
    )
    material_cost = fields.Float(
        compute="_compute_material_cost", string=_("Material Cost"), store=True
    )
    material_planned_cost_company = fields.Float(
        compute="_compute_material_planned_cost", string="Planned Cost (Company)", store=True
    )
    material_cost_company = fields.Float(
        compute="_compute_material_cost", string="Material Cost (Company)", store=True
    )
    material_purchase_cost = fields.Float(
        compute="_compute_account_cost", string=_("Purchase Cost"), store=True
    )
    material_billed = fields.Float(
        compute="_compute_account_cost", string=_("Billed Cost"), store=True
    )
    price_total_consummed = fields.Monetary(compute="_compute_prices", store=True)
    price_total_invoiced = fields.Monetary(compute="_compute_prices", store=True)

    name = fields.Text(
            string='Description', compute='_compute_name', store=True, readonly=False)
    task_edit_price = fields.Boolean(
        related='task_id.project_id.task_edit_price',
        string='Task Edit Price',
        store=True,
    )

    planned_cost_unit = fields.Float(
        string="Planned Unit Cost", compute="_compute_planned_cost_unit",
        store=True,
        # The list offers this for editing when the project plans prices per
        # task (readonly="not task_edit_price"), and the compute below assigns
        # 0 in that case so a typed value has somewhere to live. Without
        # readonly=False the ORM still treats it as a readonly computed field:
        # the view attribute is ignored, and create()/write() do not protect
        # the value, so what the user -- or an import -- writes is recomputed
        # away. Same reasoning as project.task.subcontracting.planned_cost.
        readonly=False,
    )
    
    unit_cost_override = fields.Float(
        string="Planned Unit Cost Given",
        copy=True,
        help="Unit cost named by the plan this line came from, instead of the "
             "product's own cost price. Zero means no price was named and the "
             "cost price is used.",
        # The unit cost below is derived from the catalogue, so a value written
        # into it is recomputed away the first time anything it depends on
        # moves. This field is where a named price lives instead: the compute
        # reads it, so the price survives every recompute, while a line that
        # names none keeps following the catalogue as it always has.
    )

    remarks = fields.Text(string='Remarks', readonly=False)


    # Conversie explicita
    @api.depends('product_id', 'product_id.standard_price', 'task_edit_price',
                 'unit_cost_override')
    def _compute_planned_cost_unit(self):
        for line in self:
            # With task_edit_price the unit cost is typed by the user, so the
            # compute must not assign anything: a stored computed field that is
            # left unassigned keeps its stored value. Assigning 0 here was what
            # wiped the manual price on every recompute.
            if not line.task_edit_price:
                line.planned_cost_unit = float(
                    line.unit_cost_override
                    or line.product_id.standard_price
                    or 0.0
                )
            # from_currency = self.env['res.currency'].browse(line.project_id.currency_history[1]['currency_id'])
            # line.planned_cost_unit = line.convert_price(
            #     line.planned_cost_unit, 
            #     from_currency ,
            #     line.project_id.sale_order_id.date_order
            # )
            # _logger.warning(
            #     "From currency: %s, %s", from_currency, line.planned_cost_unit
            # )

    @api.depends('product_id')
    def _compute_name(self):
        for line in self:
            if not line.product_id:
                continue

            product_ctx = {'seller_id': None, 'partner_id': None, 'lang': get_lang(line.env, line.project_id.partner_id.lang).code}
            line_without_seller = line.product_id.with_context(product_ctx)
            line.name = line._get_product_purchase_description(line_without_seller) 
                    
    def _get_product_purchase_description(self, product_lang):
        self.ensure_one()
        name = product_lang.display_name
        if product_lang.description_purchase:
            name += '\n' + product_lang.description_purchase

        return name
    
    @api.depends('requested_qty')
    def _compute_requested_state(self):
        for s in self:
            state = None
            if s.requested_qty < s.planned_qty:
                state = 'hipo_request'
            elif s.requested_qty == s.planned_qty:
                state = 'fix_request'
            elif s.requested_qty > s.planned_qty and s.planned_qty != 0:
                state = 'hiper_request'
            elif s.requested_qty > 0 and s.planned_qty == 0:
                state = 'no_plan'
            s.requested_state = state

    def _genOrd(self):
        def Convert(tup, di):
            for a, b in tup:
                di.setdefault(a, []).append(b)
            return di
        task_ids = self.filtered(lambda x: isinstance(x.id, int)).mapped("task_id.id")
        dids = {}
        if task_ids:
            self._cr.execute(
                "SELECT id, task_id from project_task_product where task_id in %s order by sequence,id",
                (tuple(task_ids),)
                )
            ids = [(task_id, i) for i, task_id in self._cr.fetchall()]
            Convert(ids, dids)
        for s in self:
            if dids.get(s.task_id.id, None):
                s.ord = dids.get(s.task_id.id).index(s.id) + 1
            else:
                s.ord = 0

    def convert_price(self, price, from_currency, date=None):
        date = date or fields.Date.today()
        if self.currency_id != from_currency:
            return from_currency._convert(
                price,
                self.currency_id,
                self.company_id or self.env.company,
                date,
            )
        return price

    def convert_company(self, price, from_currency, date=None):
        """Convert ``price`` (expressed in ``from_currency`` at ``date``) to the
        company currency, so values from different project currencies can be
        aggregated in a single reporting currency."""
        date = date or fields.Date.today()
        company = self.task_id.company_id or self.company_id or self.env.company
        target = company.currency_id
        if from_currency and from_currency != target:
            return from_currency._convert(price, target, company, date)
        return price

    @api.depends(
        'pricelist_id',
        'received_qty',
        'planned_qty',
        'consumed_qty'
        )
    def _compute_prices(self):
        for s in self:
            if s.received_qty and s.received_qty != 0:
                if s.consumed_qty:
                    s.price_total_consummed = s.material_cost / s.received_qty * s.consumed_qty
                if s.invoiced_qty:
                    s.price_total_invoiced = s.material_cost / s.received_qty * s.invoiced_qty
            else:
                s.price_total_consummed = 0.0
                s.price_total_invoiced = 0.0
    
    @api.depends("product_id", "planned_qty", "planned_cost_unit")
    def _compute_material_planned_cost(self):
        for line in self:
            line.material_planned_cost = (-1) * line.planned_cost_unit * line.planned_qty
            
            line.material_planned_cost_company = (
                (-1) * line.convert_company(
                    line.planned_cost_unit,
                    line.project_id.currency_id,
                    line.task_id.create_date
                    ) * line.planned_qty
            )
    
    @api.onchange('material_planned_cost')
    def _onchange_cost(self):
        for line in self:
            if line.task_edit_price:
                line.material_planned_cost = (-1) * line.material_planned_cost

    def _get_site_return_moves(self):
        """Done moves taking the goods out of the site warehouse, other than
        consumption: returns to the supplier or to the supply warehouse."""
        self.ensure_one()
        wh = self.task_id.project_id.warehouse_id
        return self.stock_move_ids.filtered(
            lambda m: m.state == 'done'
            and m.location_id.warehouse_id == wh
            and m.location_dest_id.warehouse_id != wh
        )

    @api.depends(
        "stock_receive_ids",
        "stock_receive_ids.value",
        "currency_id",
        "stock_move_ids.state",
    )
    def _compute_material_cost(self):
        for line in self:
            cost = 0
            cost_company = 0
            moves = [(m, 1) for m in line.stock_receive_ids]
            moves += [(m, -1) for m in line._get_site_return_moves()]
            for svl, sign in moves:
                at_date = svl.picking_id.create_date
                cost += sign * line.convert_price(svl.value, svl.company_currency_id, at_date)
                cost_company += sign * line.convert_company(svl.value, svl.company_currency_id, at_date)
            line.material_cost = (-1) * cost
            line.material_cost_company = (-1) * cost_company

    @api.depends(
        "purchase_line_ids.state",
        "purchase_line_ids.planned_qty",
        "purchase_line_ids",
        "purchase_line_ids.purchase_order_line_id.product_uom_qty",
        "purchase_line_ids.purchase_order_line_id.qty_received",
        "purchase_line_ids.purchase_order_line_id.qty_invoiced",
        "stock_move_ids.state"
    )
    def _compute_in_quantities(self):
        for line in self:
            line.purchase_qty = sum(line.purchase_line_ids.mapped("received_qty"))
            line.received_qty = (
                sum(line.stock_receive_ids.mapped("quantity"))
                - sum(line._get_site_return_moves().mapped("quantity"))
            )
            line.billed_qty = sum(line.purchase_line_ids.mapped("billed_qty"))

    @api.depends(
        "procurment_product_line_ids",
        "procurment_product_line_ids.procurement_id.state",
        "procurment_product_line_ids.to_procure_qty"
    )
    def _compute_requested_qty(self):
        for line in self:
            line.requested_qty = sum(
                line.procurment_product_line_ids.filtered(
                    lambda x: x.procurement_id.state != 'cancel'
                    ).mapped('to_procure_qty')
                )

    @api.depends(
        "stock_move_ids",
        "stock_move_ids.product_uom_qty",
        "stock_move_ids.state",
    )
    def _compute_out_quantities(self):
        consume = self.mapped("task_id.project_id.consume_loc_id")
        for line in self:
            line.consumed_qty = sum(line.stock_move_ids.filtered(
                                            lambda x: x.state in ['done'] and x.location_dest_id in consume
                                        ).mapped("quantity")
                                    ) - sum(line.stock_move_ids.filtered(
                                            lambda x: x.state in ['done'] and x.location_id in consume
                                        ).mapped("quantity")
                                    )

    @api.depends(
        "account_move_line_ids",
        "account_move_line_ids.quantity",
        "account_move_line_ids.parent_state",
        "synthetic_account_move_line_ids",
        "synthetic_account_move_line_ids.quantity",
        "synthetic_account_move_line_ids.parent_state",
    )
    def _compute_inv_quantities(self):
        for line in self:
            qty_do = qty = 0.0
            aline = self.env['account.move.line']
            aline |= line.account_move_line_ids
            aline |= line.synthetic_account_move_line_ids
            for inv_line in aline:
                if inv_line.move_id.state in ["cancel"]:
                    continue
                if inv_line.move_id.move_type == "out_invoice":
                    qty += inv_line.product_uom_id._compute_quantity(
                        inv_line.quantity, line.uom_id
                    )
                elif inv_line.move_id.move_type == "out_refund":
                    qty -= inv_line.product_uom_id._compute_quantity(
                        inv_line.quantity, line.uom_id
                    )
            line.to_invoice_qty = line.qtyAchieved() - qty
            line.invoiced_qty = qty

    @api.depends(
        "stock_outer_ids",
        "stock_outer_ids.value",
        "purchase_qty",
        "billed_qty",
        "currency_id",
    )
    def _compute_account_cost(self):
        for line in self:
            purchase_cost = 0
            for svl in line.stock_outer_ids:
                at_date = svl.date
                purchase_cost += line.convert_price(svl.value, svl.company_currency_id, at_date)
            line.material_purchase_cost = (-1) * purchase_cost
            line.material_billed = (line.purchase_qty>0 and line.billed_qty>0) and line.material_purchase_cost/line.purchase_qty*line.billed_qty or 0

    
    @api.depends(
        'stock_move_ids',
        "stock_move_ids.product_uom_qty",
        "stock_move_ids.state",
        'task_id'
    )
    def _compute_moves(self):
        for s in self:
            stock = s.stock_move_ids
            wh = s.task_id.project_id.warehouse_id
            spl = s.task_id.project_id.supply_warehouse_id
            # entries into the site only: internal steps (Input -> Stock) are not receptions
            s.stock_receive_ids = [(6, 0, stock.filtered(
                lambda x: x.state=='done' and x.location_dest_id.warehouse_id==wh
                and x.location_id.warehouse_id!=wh
                and x.location_dest_id!=s.task_id.project_id.consume_loc_id
                ).ids)]
            s.stock_consume_ids = [(6, 0, stock.filtered(
                lambda x: x.state=='done' and x.location_dest_id==s.task_id.project_id.consume_loc_id
                ).ids)]
            stock_outer_ids = stock.filtered(
                lambda x: x.state=='done' and x.location_dest_id.warehouse_id==spl
                ).ids + stock.filtered(
                lambda x: x.state=='done' and x.location_id.id==self.env.ref('stock.stock_location_suppliers').id
                ).ids
            s.stock_outer_ids = [(6, 0, stock_outer_ids)]

    @api.depends(
        'task_id.project_id.warehouse_id',
        'purchase_line_ids.state',
        'purchase_line_ids.purchase_qty',
        'purchase_line_ids.received_qty',
        'purchase_line_ids.warehouse_id',
        'stock_move_ids.state',
        'stock_move_ids.product_qty',
    )
    def _get_quantity_in_progress(self):
        for pline in self:
            wh = pline.task_id.project_id.warehouse_id
            purchases = pline.purchase_line_ids.filtered(lambda x: x.state != 'cancel')
            transfers = pline.stock_move_ids.filtered(
                lambda m: m.state not in ('done', 'cancel')
                and m.location_dest_id.warehouse_id == wh
                and m.location_id.warehouse_id != wh
                and m.location_id.usage != 'supplier'
            )
            pline.product_qty_in_progress = sum(
                line.purchase_qty - line.received_qty
                for line in purchases.filtered(lambda x: x.warehouse_id == wh)
            ) + sum(transfers.mapped('product_qty'))
            pline.purchase_qty_in_progress = sum(pline.purchase_line_ids.mapped('planned_qty')) - sum(pline.purchase_line_ids.mapped('received_qty'))
            
    def _move_planned_date(self, task_date):
        return self.filtered(lambda x: x.product_qty_in_progress == 0).write({'planned_date': task_date})
                
    def default_get(self, fieldList):
        res = super(ProjectTaskProduct, self).default_get(fieldList)
        task_date = self.env['project.task'].browse(res.get('task_id'))._planned_day()
        if task_date:
            res['planned_date'] = task_date
        return res

    def moveBySetting(self, strType):
        moves = self.env['stock.move']
        if strType=='consume':
            moves |= self.stock_consume_ids
        elif strType in ['received', 'planned']:
            moves |= self.stock_receive_ids
        if self._context.get('invoice_id'):
            moves = moves.filtered(lambda x: x.picking_id.construction_invoice_id.id == self._context.get('invoice_id'))
        return moves

    def moveAchieved(self):
        moves = self.env['stock.move']
        for task_product in self:
            moves |= task_product.moveBySetting(task_product.task_id.project_id.invoice_method)
        return moves

    def qtyBySetting(self, strType):
        qty = 0
        if strType=='consume':
            qty = self.consumed_qty
        elif strType=='received':
            qty = self.received_qty
        elif strType=='planned':
            qty = self.planned_qty
        return qty

    def qtyAchieved(self):
        return self.qtyBySetting(self.task_id.project_id.invoice_method)

    def launch_replenishment(self, qty, replenishment, wh=None, route=None, location=None, planned_date=None):
        uom_reference = self.product_id.uom_id

        quantity = self.uom_id._compute_quantity(qty, uom_reference)
        if not any([wh, location]):
            raise UserError(_("No warehouse or stock location [project_task_product/launch_replenishment]"))
        try:
            values = {
                    'warehouse_id': wh,
                    'date_planned': planned_date or datetime.now().date(),
                    # Odoo 19: procurement.group -> stock.reference; the move is
                    # linked through reference_ids (was group_id).
                    'reference_ids': replenishment,
                    'task_id': self.task_id.id,
                    'task_product_ids': [(4, self.id)],
                    'task_product_id': self,
                }
            if 'procurement_source_id' in self._context:
                proc_line = self.procurment_product_line_ids.filtered(lambda x: x.procurement_id.id == self._context.get('procurement_source_id'))
                values.update({
                    'procurement_ids': [(4, self._context.get('procurement_source_id'))],
                    'supplierinfo_name': proc_line and proc_line.supplier_id or None
                    })
            if route:
                values.update({
                    'route_ids': route,
                    })
            procurement = self.env['stock.rule'].Procurement(
                    self.product_id,
                    quantity,
                    uom_reference,
                    location or wh.lot_stock_id,
                    "%s / %s" % (self.task_id.project_id.name,self.task_id.name),
                    "%s / %s" % (self.task_id.project_id.name,self.task_id.name),
                    self.company_id,
                    values
                )
        except UserError as error:
            _logger.info(error)
        else:
            return procurement

    def runProcurement(self, route=None, wh=None):
        task = self.task_id
        project = task.project_id
        if not wh:
            wh = project.warehouse_id
        index = project.warehouse_id==wh and 1 or 0
        procurements = []

        replenishment = self.env['stock.reference'].create({
            'partner_id': project.user_id.partner_id.id,
            'task_id': self.task_id.id
        })

        for product_line in self.filtered(lambda x: x.compute_purchase_move()[index] > 0 ):
            proc = product_line.launch_replenishment(
                product_line.compute_purchase_move()[index], 
                replenishment, 
                wh, 
                route=route, 
                planned_date=product_line.planned_date
                )
            if proc:
                procurements.append(proc)
        self.env['stock.rule'].with_context(clean_context(self.env.context)).run(procurements)

    def compute_purchase_move(self):
        x = y = 0
        if len(self)==0:
            return [x, y]
        for s in self:
            qty = s.received_qty + s.product_qty_in_progress
            if s.purchase_qty_in_progress <= qty:
                qty -= s.purchase_qty_in_progress
                project = s.task_id.project_id
                if not self.project_id.company_id.purchase_force_qty:
                    wh_ids = [project.supply_warehouse_id.id]
                    qty_dict = s.product_id.with_context(warehouse=wh_ids, task=s.task_id.id)._compute_quantities_dict(None, None, None)
                    qty -= qty_dict[s.product_id.id]['qty_available']
                x += qty > 0 and qty or 0
            y += s.requested_qty - s.product_qty_in_progress - s.received_qty
        return [x, y]


    def listAchievedTransfers(self):
        return self.moveAchieved()

    def action_show_details(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }
    
    def _incrementParentTask(self, tasks=None):
        if tasks:
            tasks._incrementCostTask()
        else:
            self.mapped("task_id")._incrementCostTask()
    
    def _cashflow_name(self):
        return self.product_id.display_name

    @api.model_create_multi
    def create(self, values):
        # Fără dată, materialul se planifică pe ziua sarcinii (nu pe ziua
        # creării): importuri, vânzare, adăugare din cod.
        tasks = self.env['project.task']
        for vals in values:
            if vals.get('task_id') and not vals.get('planned_date'):
                vals['planned_date'] = tasks.browse(vals['task_id'])._planned_day()
        records = super(ProjectTaskProduct, self).create(values)
        records._create_budget_lines()
        records._incrementParentTask()
        return records
    
    def write(self, values):
        res = super(ProjectTaskProduct, self).write(values)
        self._sync_budget_lines()
        self._incrementParentTask()
        return res
    
    def unlink(self):
        self._incrementParentTask()
        return super().unlink()
