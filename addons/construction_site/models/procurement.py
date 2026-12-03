from odoo import api, fields, models
from odoo.tools.translate import _
from odoo.exceptions import AccessError, ValidationError, UserError
from datetime import datetime
import logging
from odoo.tools import get_lang
from odoo.tools.misc import clean_context

from .procurement_chatter import mirror_chatter_message, should_mirror

_logger = logging.getLogger(__name__)

class MakeProcurement(models.Model):
    _name = "project.site.procurement"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Procurement Document"

    name = fields.Char(default='/')
    task_id = fields.Many2one("project.task", "Parent Task", ondelete="cascade")
    project_id = fields.Many2one("project.project", "Project")
    posible_wh_ids = fields.Many2many("stock.warehouse", compute="_compute_wh_ids")
    warehouse_id = fields.Many2one("stock.warehouse", string="Destination warehouse")
    location_id = fields.Many2one("stock.location", related="warehouse_id.lot_stock_id", string="Warehouse")
    task_product_ids = fields.One2many("project.site.procurement.product", "procurement_id", string="Replenishment tasks")
    route_id = fields.Many2one("stock.route", "Prefered Route")
    route_type = fields.Selection([
                ('buy', 'Buy'),
                ('transfer', 'Transfer'),
                ])
    procurement_type = fields.Selection([
            ('in_site',"To Construction Site"),
            ('in_supply_warehouse', "To supply warehouse")
            ], string="Procurement Type", default='in_site', required=True)
    state = fields.Selection(
        [
            ('draft','Draft'),
            ('to-purchase','Procure'),
            ('done','Done'),
            ('cancel','Cancel'),
            ], default="draft")
    stock_move_ids = fields.Many2many("stock.move", relation="procurement_move_objs", column1="procurement_id", column2="stock_move_id", string="Stock Move")
    purchase_line_ids = fields.Many2many("purchase.order.line", 
                                         relation="procurement_purchase_objs", 
                                         column1="procurement_id", 
                                         column2="purchase_order_line_id", 
                                         string="Purchase Line")
    executed_date = fields.Datetime()
    stock_user_ids = fields.Many2many("res.users")

    stock_inform_user_ids = fields.Many2many("res.users", relation="stock_procurement_inform")
    permit_stock_inform_user_ids = fields.Many2many("res.users", related="project_id.stock_inform_user_ids")
    purchase_inform_user_ids = fields.Many2many("res.users", relation="purchase_procurement_inform")
    permit_purchase_inform_user_ids = fields.Many2many("res.users", related="project_id.purchase_inform_user_ids")
    
    purchase_count = fields.Integer(compute="_compute_documents")
    picking_count = fields.Integer(compute="_compute_documents")
    
    company_id = fields.Many2one("res.company", related="warehouse_id.company_id", store=True)
    tag_ids = fields.Many2many(comodel_name="project.tags")

    @api.onchange('warehouse_id')
    def _compute_default_route(self):
        if self.warehouse_id:
            self.route_id = self.warehouse_id.buy_pull_id.route_id
    
    
    @api.depends('name', 'procurement_type', 'route_id', 'task_id')
    def _compute_display_name(self):
        values = dict(self._fields['procurement_type'].selection)
        for s in self:
            # Once the procurement has been executed it carries its own
            # sequence number (e.g. PROC/1/00001); show it so purchase orders
            # and origin links reference the procurement number. Drafts share
            # name='/', so fall back to a descriptive label to keep them
            # distinguishable in the creation wizard.
            if s.name and s.name != '/':
                s.display_name = s.name
            else:
                s.display_name = f"{values[s.procurement_type]} => {s.route_id.display_name}/{s.task_id.display_name}"

    @api.depends('project_id')
    def _compute_wh_ids(self):
        for s in self:
            posible_wh_ids = []
            if s.project_id.warehouse_id:
                posible_wh_ids += [(4, s.project_id.warehouse_id.id)]
            if s.project_id.supply_warehouse_id:
                posible_wh_ids += [(4, s.project_id.supply_warehouse_id.id)]
            s.posible_wh_ids = posible_wh_ids

    def _compute_documents(self):
        for s in self:
            s.purchase_count = len(s.sudo().purchase_line_ids.mapped("order_id"))
            s.picking_count = len(s.sudo().stock_move_ids.mapped("picking_id"))
            
    def _getRoutes(self, project):
        routes = project.warehouse_id.resupply_route_ids.ids
        if project.warehouse_id.buy_to_resupply:
            routes = [project.warehouse_id.buy_pull_id.route_id.id] + routes
        return routes

    def _getDefaultRoute(self, routes):
        if not routes:
            raise ValidationError(_("No routes found for project! Make sure you have created a project warehouse."))
        return routes[0]

    @api.onchange('project_id')
    def _change_project(self):
        ids = []
        if self.project_id:
            ids = self._getRoutes(self.project_id)
        res = {
            'domain':{
                'route_id': [('id','in',ids)],
                },
            }
        if ids:
            res.update({
                'value':{
                    'route_id': self._getDefaultRoute(ids)
                    }
                })
        return res

    @api.onchange('route_id')
    def _change_route(self):
        res = {}
        if self.route_id and self.project_id:
            _Pool = None
            _route_type = None
            if self.project_id.warehouse_id.buy_pull_id.route_id == self.route_id:
                _Pool = self.project_id.purchase_inform_user_ids
                _route_type = 'buy'
            else:
                _Pool = self.project_id.stock_inform_user_ids
                _route_type = 'transfer'
            res = {
                    'values': {
                        'route_type': _route_type,
                        },
                    'domain':{
                        'purchase_inform_user_ids': [('id','in', _Pool.ids)]
                        },
                }
        return res

    def _colect_project_subtask(self, task, mode = 'in_site'):
        taskObj = self.env['project.task']
        if task.need_procurement:
            taskObj |= task
        index = mode=='in_site' and 1 or 0
        for t in task.child_ids.filtered(lambda x: x.task_product_ids.compute_purchase_move()[index] > 0 or x.child_ids):
            qty = t.task_product_ids.compute_purchase_move()[index]
            if t.child_ids:
                taskObj |= self._colect_project_subtask(t, mode = mode)
            elif qty > 0:
                taskObj |= t
        return taskObj


    @api.depends('task_id','project_id', 'procurement_type')
    def _colect_task_products(self):
        task_ids = []
        if self.task_id:
            task_ids = self._colect_project_subtask(self.task_id)
        else:
            task_ids = self.project_id.task_ids.mapped(lambda x: self._colect_project_subtask(x, mode = self.procurement_type))
        self.task_product_ids = [(6, 0, task_ids.mapped('task_product_ids').ids)]

    def _load_materials(self):
        res = {}
        task_ids = None
        if self.task_id:
            task_ids = self._colect_project_subtask(self.task_id)
            if not task_ids:
                subtree = self.task_id.search([('id', 'child_of', self.task_id.id)])
                task_ids = subtree.filtered(lambda t: t.need_procurement or any(
                    (tp.planned_qty - tp.requested_qty) > 0 for tp in t.task_product_ids
                ))
        elif self.project_id:
            task_ids = self.project_id.task_ids.mapped(lambda x: self._colect_project_subtask(x, mode = self.procurement_type))
        if task_ids:
            res['task_product_ids'] = [(0, 0, {
                'project_id': t.task_id.project_id.id,
                'task_id': t.task_id.id,
                'task_product_id': t.id,
                'product_id': t.product_id.id,
                'name': t.name,
                'to_procure_qty': t.planned_qty - t.requested_qty,
                'planned_date': t.planned_date
            }) for t in task_ids.mapped('task_product_ids') if t.planned_qty - t.requested_qty > 0]
        return res

    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        if should_mirror(self, message):
            # sudo() on the reads: the poster may have no access to purchase
            # orders or pickings, the links themselves are not confidential.
            linked = self.sudo()
            mirror_chatter_message(self, message, [
                linked.purchase_line_ids.mapped("order_id"),
                linked.stock_move_ids.mapped("picking_id"),
            ])
        return message

    def informUsers(self):
        """Tell the buyers / storekeepers that this procurement needs them.

        Every user is subscribed to the document once and gets one open To-Do.
        ``executeProcurement`` calls this both on Execute and once the purchase
        orders / transfers are generated, so without that de-duplication the
        same person received the same notification twice.
        """
        todo_type = self.env.ref('mail.mail_activity_data_todo')
        for procurement in self:
            # Buyers and storekeepers are notified independently: a transfer
            # procurement has no purchase user at all and used to be silent.
            users = procurement.purchase_inform_user_ids | procurement.stock_inform_user_ids
            if not users:
                continue
            procurement_sudo = procurement.sudo()

            # Follow the document, so that a message written in its chatter
            # reaches them through the standard Odoo notification - once.
            partners = users.partner_id - procurement_sudo.message_follower_ids.partner_id
            if partners:
                procurement_sudo.message_subscribe(partner_ids=partners.ids)

            # mail.activity notifies its assignee on its own, so a second
            # To-Do for the same user means a second mail.
            pending_users = procurement_sudo.activity_ids.filtered(
                lambda activity: activity.activity_type_id == todo_type
            ).user_id
            for user in users - pending_users:
                procurement.activity_schedule(
                    'mail.mail_activity_data_todo',
                    note=_('TODO: %(user)s require for %(object_name)s',
                        user=self.env.user.name,
                        object_name=procurement.display_name),
                    user_id=user.id
                    )

    def _getSequence(self):
        seq_id = None
        seqObj = self.env['ir.sequence'].sudo()
        code = f'sequence.procurement.{self.company_id.id}'
        seq_ids = seqObj.search([('code', '=', code), ('company_id', 'in', [self.company_id.id, False])], order='company_id')
        if not seq_ids:
            seq_id = seqObj.create({
                        'name': f'Procurement Sequence {self.company_id.name}',
                        'prefix': f"PROC/{self.company_id.id}/",
                        'padding': 5,
                        'code': code,
                        'company_id': self.company_id.id,
                        'implementation': 'no_gap',
                    })
        else:
            seq_id = seq_ids[0]
        return seq_id

    def _match_task_products(self):
        """Link every procurement line to the plan line it buys.

        A line loaded from the plan already names its plan line: the same
        product may be planned several times on one task and date, told apart
        by its description, and the first of them is not necessarily this one.
        Any other line is matched on product and date, preferring the plan
        line with the same description, and a new plan line is created when
        none fits.
        """
        for t in self.task_product_ids:
            if t.task_product_id.task_id == t.task_id and t.task_product_id.product_id == t.product_id:
                continue
            task_product = t.task_id.task_product_ids.filtered(lambda x: x.product_id.id == t.product_id.id and x.planned_date == t.planned_date)
            task_product = task_product.filtered(lambda x: x.name == t.name) or task_product
            if task_product:
                t.task_product_id = task_product[0].id
            else:
                task_product = self.env['project.task.product'].create({
                    'product_id': t.product_id.id,
                    'name': t.name,
                    'planned_qty': 0,
                    'task_id': t.task_id.id,
                    'planned_date': t.planned_date
                })
                t.task_product_id = task_product.id

    def executeProcurement(self):
        if self.state == 'done':
            raise ValidationError(_("Execution on done procurement is not permited"))

        if self.state=='draft':
            seq = self._getSequence()
            if not seq:
                raise ValidationError("No procurement Sequence\nContact Developer")
            if not self.purchase_inform_user_ids and self.route_type == 'buy':
                raise ValidationError(_("Puchase inform users is required"))
            if not self.stock_inform_user_ids and self.route_type == 'transfer':
                raise ValidationError(_("Stock inform users is required"))
            self.informUsers()
            self.state = 'to-purchase'
            self.name = seq.next_by_id()
            return True
        
        # Save match names
        self.action_presave_form()
        
        if self.env.user not in self.purchase_inform_user_ids:
            raise ValidationError("Action forbiden!\nYou're not one of the purchase users.")

        if not all(self.task_product_ids.mapped(lambda x: len(x.supplier_id)==1)):
            raise ValidationError("All product for procurement need at last one supplier:\n" +
                                  "\n".join([f"{p.product_id.display_name} -> [--]" for p in self.task_product_ids.filtered(lambda x: not x.supplier_id)]))

        self._match_task_products()

        task_ids = self.task_product_ids.mapped("task_id")
        project_id = task_ids.mapped("project_id")
        need_procurement_tasks = task_ids and task_ids.filtered(lambda x: x.need_procurement) or project_id.mapped('task_ids').filtered(lambda x: x.need_procurement)

        # Recheck supplier
        self.action_check_supplier()

        procure_in_tasks = self.task_id.ids
        if self._context.get('entyre_projects') or not procure_in_tasks:
            procure_in_tasks = need_procurement_tasks.ids

        for proc in self:
            wh = proc.procurement_type != 'in_site' and proc.task_id.project_id.supply_warehouse_id or None
            proc.task_product_ids.runProcurement(route=proc.route_id, wh=wh)
            
        self.state = 'done'
        self.executed_date = fields.Datetime().now()
        purchase_lines = self.sudo().purchase_line_ids
        if purchase_lines:
            orders = purchase_lines.mapped("order_id")
            orders.write({
                'user_id': self.env.user.id,
            })
            for order in orders:
                task = purchase_lines.filtered(lambda line: line.order_id == order).task_id
                if task and len(task) == 1:
                    order.write({'task_id': task[0].id})
                # Posted as a 'notification', so it is not mirrored back on the
                # procurement it already points to.
                order.sudo().message_post_with_source(
                    'mail.message_origin_link',
                    render_values={'self': order, 'origin': self},
                    subtype_xmlid='mail.mt_note',
                )
        self.informUsers()
        return True
                    
    def action_open_procurement(self, domain):
        action = self.sudo().env.ref('construction_site.project_site_procurement_action').read()[0]
        if self._context.get('create_procurement', None):
            action.update({
                'context': self._context.copy(),
                'views': [(False, 'form'),(False, 'list')],
                'search_view': "{}"
            })
        else:
            action.update({
                'domain': domain
                })
        return action

    def action_view_transfer(self):
        action = self.sudo().env.ref('stock.action_picking_tree_all').read()[0]
        action.update({
            'domain': [('id','in',self.stock_move_ids.mapped("picking_id.id"))]
            })
        return action
    
    def action_view_purchases(self):
        action = self.sudo().env.ref('purchase.purchase_rfq').read()[0]
        action.update({
            'domain': [('id','in',self.purchase_line_ids.mapped("order_id.id"))]
            })
        return action
    
    def action_check_supplier(self):
        for s in self:
            s.task_product_ids._reCheckSupplier()
            
    def action_presave_form(self):
        for s in self:
            s.task_product_ids._SaveForm()

    def load_materials_planned(self):
        res = self._load_materials()
        self.write(res)

    def _incrementParentTask(self, tasks=None):
        # If caller provides an explicit `tasks` recordset, respect it
        # (even when empty) — this avoids accessing `self` after the
        # record(s) may have been unlinked. When `tasks` is None we
        # compute it from `self` as before.
        if tasks is None:
            tasks = self.mapped("task_id")
        if tasks:
            tasks._incrementCostTask()

    def cancelProcurement(self):
        if self.write({'state': 'cancel'}):
            self._incrementParentTask()

    def unlink(self):
        if any([s.state not in ['cancel'] for s in self]):
            raise UserError(_("Delete procurement is permited just in status Cancel"))
        tasks = self.mapped("task_id")
        res = super().unlink()
        self._incrementParentTask(tasks=tasks)
        return res

    def _get_report_base_filename(self):
        return self.name.replace('/', '_')

class MakeProcurementProduct(models.Model):
    _name = "project.site.procurement.product"
    _inherit = ['portal.mixin', 'mail.thread']

    procurement_id = fields.Many2one("project.site.procurement", ondelete="cascade")
    project_id = fields.Many2one("project.project", "Project", required=True)
    company_id = fields.Many2one("res.company", related="project_id.company_id", store=True, index=True)
    task_id = fields.Many2one("project.task", "Task", required=True, ondelete="cascade",  domain="[('project_id', '=', project_id)]")
    task_product_id = fields.Many2one("project.task.product")
    product_id = fields.Many2one("product.product", string="Product", required=True)
    to_procure_qty = fields.Float(string="Procure Qty", required=True)
    product_uom_id = fields.Many2one("uom.uom", string="UOM", related="product_id.uom_id", store=True)
    planned_date = fields.Date(string="Planned Receive Date", default=fields.Date.today)
    supplier_id = fields.Many2one("res.partner")
    restrict_product = fields.Boolean(default=False)
    name = fields.Text(string='Description')
    
    def _default_purchase_description(self, product_id, partner_id=None):
        if not product_id:
            return False
        product_ctx = {
            'seller_id': None,
            'partner_id': None,
            'lang': get_lang(self.env, partner_id and partner_id.lang or None).code,
        }
        product = product_id.with_context(product_ctx)
        return self._get_product_purchase_description(product)

    def _get_product_purchase_description(self, product_lang):
        name = product_lang.display_name
        if product_lang.description_purchase:
            name += '\n' + product_lang.description_purchase

        return name
    
    @api.onchange('product_id')
    def _onchange_product_id_set_name(self):
        for line in self:
            if line.product_id and not line.name:
                line.name = line._default_purchase_description(
                    line.product_id, line.project_id.partner_id
                )
            
    @api.onchange('restrict_product')
    def _onchange_restrict_product(self):
        vals = {'domain':{}}
        if self.restrict_product and self.task_id:
            vals['domain'].update({'product_id': [('id','in',self.task_id.task_product_ids.mapped("product_id.id"))]})
        elif not self.restrict_product:
            vals['domain'].update({'product_id': []})
        return vals
    
    @api.onchange('task_id')
    def _onchange_task_id(self):
        vals = {'domain':{}}
        if self.task_id and self.restrict_product:
            vals['domain'].update({'product_id': [('id','in',self.task_id.task_product_ids.mapped("product_id.id"))]})
        elif not self.restrict_product:
            vals['domain'].update({'product_id': []})
        return vals
    
    @api.onchange('task_id')
    def _onchange_task(self):
        self.planned_date = self.task_id.planned_date_begin or fields.Date.today()

    @api.model_create_multi
    def create(self, values):
        for value in values:
            if not value.get('name') and value.get('product_id'):
                product = self.env['product.product'].browse(value['product_id'])
                partner = value.get('project_id') and self.env['project.project'].browse(value['project_id']).partner_id
                value['name'] = self._default_purchase_description(product, partner)
            value['supplier_id'] = self._getSupplier(value)
        return super(MakeProcurementProduct, self).create(values)

    def _reCheckSupplier(self):
        for s in self.filtered(lambda x: not x.supplier_id):
            data = s.read(['to_procure_qty','planned_date','product_id'])[0]
            data.update({'product_id':s.product_id.id})
            s.supplier_id = self._getSupplier(data)

    def _createSupplierValues(self, **kw):
        value = {}
        prod_supplier = self.env['product.supplierinfo']
        for index, val in prod_supplier._fields.items():
            if index in kw:
                value[index] = kw.get(index)
        return value

    def createSupplier(self, product_id=None, partner_id=None, **kw):
        if product_id:
            kw.update({
                'product_id': product_id,
                })
        if partner_id:
            kw.update({
                'partner_id': partner_id,
                })
        value = self._createSupplierValues(**kw)
        # achizitorul alege furnizorul, fara drept pe lista de preturi a produsului
        prod_supplier = self.env['product.supplierinfo'].sudo()
        existing = prod_supplier.search([
            ('product_id', '=', value.get('product_id')),
            ('partner_id', '=', value.get('partner_id')),
        ], limit=1)
        return (existing or prod_supplier.create(value)).sudo(False)

    def _SaveForm(self):
        return True

    def write(self, value):
        if value.get('product_id'):
            if len(self)==1:
                val = self.read(['to_procure_qty','planned_date','product_id'])[0]
                val.update(value)
                if not self.supplier_id and not value.get('supplier_id', None):
                    value['supplier_id'] = self._getSupplier(val)
        return super(MakeProcurementProduct, self).write(value)

    def _getSupplier(self, value):
        supplier = None
        try:
            if value.get('product_id', None):
                product_id = self.env['product.product'].browse(value.get('product_id'))
                if value.get('planned_date') and isinstance(value.get('planned_date'), str):
                    value['planned_date'] = datetime.strptime(value.get('planned_date'),'%Y-%m-%d').date()
    
                if product_id:
                    supplier = product_id.with_company(self.env.company.id)._select_seller(
                        quantity=value.get('to_procure_qty', 0),
                        date=max(value.get('planned_date'), fields.Date.today()),
                        uom_id=product_id.uom_id
                        )
                if 'supplier_id' in value:

                    getSupl = lambda y: product_id.supplier_ids.filtered(lambda x: x.partner_id.id==y)

                    if supplier and supplier.partner_id.id != value.get('supplier_id'):
                        supplier = getSupl(value.get('supplier_id'))
                        if not supplier:
                            product_id.supplier_ids = [(0, 0, {
                                'partner_id': value.get('supplier_id')
                                })]
                            supplier = getSupl(value.get('supplier_id'))
        except Exception as e:
            _logger.info(f"Error on filter supplier {e}")
        return supplier and supplier.partner_id.id or None

    def unlink(self):
        self.write({'to_procure_qty':0})
        return super().unlink()


    def launch_replenishment(self, qty, replenishment, wh=None, route=None, location=None, planned_date=None, name=None):
        uom_reference = self.product_id.uom_id

        quantity = self.product_uom_id._compute_quantity(qty, uom_reference)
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
                    'task_product_ids': [(4, self.task_product_id.id)],
                    'task_product_id': self.task_product_id,
                    'project_id': self.project_id.id,
                    'name': name or None,
                    'product_description': name or None,
                }
            proc_line = self
            line_values = {
                'product_id': self.product_id.id,
                'product_name': self.product_id.name,
                'partner_id': self.supplier_id.id,
            }
            supplier = self.createSupplier(**line_values)
            values.update({
                    'procurement_ids': [(4, self.procurement_id.id)],
                    'supplierinfo_id': supplier,
                    'supplierinfo_name': proc_line.supplier_id or None
                    })
            if route:
                values.update({
                    'route_ids': route,
                    })
            origin = "%s / %s" % (self.task_id.project_id.name, self.task_id.name)
            procurement_name = name if name else origin
            procurement = self.env['stock.rule'].Procurement(
                    self.product_id,
                    quantity,
                    uom_reference,
                    location or wh.lot_stock_id,  # Location
                    procurement_name,
                    origin,
                    self.procurement_id.company_id,
                    values  # Values
                )
        except UserError as error:
            # fara drept, aprovizionarea ar trece in Done fara comanda
            if isinstance(error, AccessError):
                raise
            _logger.info(error)
        else:
            return procurement

    def runProcurement(self, route=None, wh=None):
        task = self.task_id
        project = task.project_id
        if not wh:
            wh = project.warehouse_id
        index = project.warehouse_id == wh and 1 or 0
        procurements = []

        replenishment = self.env['stock.reference'].create({
            'name': f"{project.name} / {task.name}",
            'partner_id': project.user_id.partner_id.id,
            'task_id': self.task_id.id
        })

        for product_line in self:
            proc = product_line.launch_replenishment(
                product_line.to_procure_qty,
                replenishment,
                wh,
                route=route,
                planned_date=product_line.planned_date,
                name=product_line.name
                )
            if proc:
                procurements.append(proc)
        company = project.company_id or self.env.company
        self.env['stock.rule'].with_context(
            clean_context(self.env.context),
            procure_services=company.procure_services,
        ).run(procurements)
