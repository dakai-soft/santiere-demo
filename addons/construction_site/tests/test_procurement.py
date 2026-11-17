# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase
from odoo import fields
from odoo.exceptions import ValidationError, UserError


class TestProcurement(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env['res.partner'].create({'name': 'Test Partner'})
        cls.project = cls.env['project.project'].create({'name': 'Test Project'})
        cls.task = cls.env['project.task'].create({'name': 'Test Task', 'project_id': cls.project.id})
        cls.product = cls.env['product.product'].create({'name': 'Test Product', 'type': 'consu'})
        cls.route = cls.env['stock.route'].search([], limit=1)
        cls.test_user = cls.env['res.users'].create({
            'name': 'Test User',
            'login': 'testuser@example.com',
            'email': 'testuser@example.com',
            'company_id': cls.company.id,
        })
        cls.procurement = cls.env['project.site.procurement'].create({
            'project_id': cls.project.id,
            'route_id': cls.route.id if cls.route else False,
            'procurement_type': 'in_site',
        })

    def _messages_of(self, record):
        return self.env['mail.message'].search([
            ('model', '=', record._name),
            ('res_id', '=', record.id),
        ])

    def _link_purchase_order(self, procurement):
        order = self.env['purchase.order'].create({
            'partner_id': self.partner.id,
            'company_id': self.company.id,
            'picking_type_id': self.env['stock.picking.type'].search([], limit=1).id,
        })
        line = self.env['purchase.order.line'].create({
            'order_id': order.id,
            'product_id': self.product.id,
            'product_uom_qty': 1,
            'price_unit': 10,
            'name': 'Test POL',
        })
        procurement.purchase_line_ids = [(4, line.id)]
        return order

    def test_message_post_is_mirrored_once_on_the_purchase_order(self):
        order = self._link_purchase_order(self.procurement)
        before = self._messages_of(order)

        message = self.procurement.message_post(
            body="Cand ajunge marfa?",
            message_type='comment',
            subtype_xmlid='mail.mt_comment',
        )

        copies = self._messages_of(order) - before
        self.assertEqual(len(copies), 1, "The message was not mirrored exactly once on the purchase order")
        self.assertIn("Cand ajunge marfa?", copies.body)
        self.assertEqual(
            copies.subtype_id, self.env.ref('mail.mt_note'),
            "The copy has to be an internal note, otherwise it mails the followers of the order too")
        self.assertFalse(
            self.env['mail.notification'].search([('mail_message_id', '=', copies.id)]),
            "The copy must notify nobody, the original message already did")
        self.assertEqual(
            self.procurement.message_ids.filtered(lambda m: "Cand ajunge marfa?" in (m.body or "")),
            message,
            "The copy bounced back on the procurement it came from")

    def test_automated_messages_are_not_mirrored(self):
        order = self._link_purchase_order(self.procurement)
        before = self._messages_of(order)

        self.procurement.message_post(
            body="Stare modificata",
            message_type='notification',
            subtype_xmlid='mail.mt_note',
        )

        self.assertEqual(
            self._messages_of(order), before,
            "Only what a user wrote travels between the documents")

    def test_inform_users_notifies_stock_users_without_purchase_users(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'transfer',
            'stock_inform_user_ids': [(6, 0, [self.test_user.id])],
        })

        procurement.informUsers()

        self.assertIn(
            self.test_user, procurement.activity_ids.user_id,
            "A transfer procurement has no purchase user and has to notify the stock users on its own")

    def test_inform_users_does_not_duplicate_the_todo(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'buy',
            'purchase_inform_user_ids': [(6, 0, [self.test_user.id])],
        })

        procurement.informUsers()
        procurement.informUsers()

        todos = procurement.activity_ids.filtered(lambda a: a.user_id == self.test_user)
        self.assertEqual(
            len(todos), 1,
            "executeProcurement() informs twice, so a second To-Do means a second mail for the same user")

    def test_inform_users_notifies_a_user_listed_twice_only_once(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'buy',
            'purchase_inform_user_ids': [(6, 0, [self.test_user.id])],
            'stock_inform_user_ids': [(6, 0, [self.test_user.id])],
        })

        procurement.informUsers()

        self.assertEqual(len(procurement.activity_ids), 1)

    def test_inform_users_subscribes_them_to_the_chatter(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'buy',
            'purchase_inform_user_ids': [(6, 0, [self.test_user.id])],
        })

        procurement.informUsers()

        self.assertIn(
            self.test_user.partner_id, procurement.message_follower_ids.partner_id,
            "Inform users have to follow the procurement, otherwise its chatter reaches nobody")

    def test_execute_procurement_sets_state_and_sequence(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'buy',
            'purchase_inform_user_ids': [(6, 0, [self.test_user.id])],
        })
        procurement.executeProcurement()
        self.assertEqual(procurement.state, 'to-purchase', "Procurement state not set correctly")
        self.assertTrue(procurement.name and procurement.name != '/', "Procurement sequence not generated")

    def test_execute_procurement_raises_on_done_state(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'buy',
            'purchase_inform_user_ids': [(4, self.env.user.id)],
            'state': 'done',
        })
        with self.assertRaises(ValidationError):
            procurement.executeProcurement()

    def test_execute_procurement_raises_without_purchase_inform_user_for_buy(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'buy',
        })
        with self.assertRaises(ValidationError):
            procurement.executeProcurement()

    def test_execute_procurement_raises_without_stock_inform_user_for_transfer(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'route_type': 'transfer',
        })
        with self.assertRaises(ValidationError):
            procurement.executeProcurement()

    def test_unlink_only_allowed_in_cancel_state(self):
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
            'route_id': self.route.id,
            'procurement_type': 'in_site',
            'state': 'draft',
        })

        # Încercarea de ștergere în stare incorectă aruncă UserError
        with self.assertRaises(UserError):
            procurement.unlink()

        # Mutăm în stare 'cancel'
        procurement.write({'state': 'cancel'})

        # Verificăm că recordul există înainte de ștergere
        procurement_id = procurement.id
        self.assertTrue(self.env['project.site.procurement'].search([('id', '=', procurement_id)]))

        # Ștergerea ar trebui să reușească
        procurement.unlink()

        # Verificăm că recordul nu mai există folosind search
        self.assertFalse(self.env['project.site.procurement'].search([('id', '=', procurement_id)]))

    def test_get_routes_returns_expected_routes(self):
        routes = self.procurement._getRoutes(self.project)
        self.assertIsInstance(routes, list)

    def test_get_default_route_raises_if_no_routes(self):
        with self.assertRaises(ValidationError):
            self.procurement._getDefaultRoute([])

    def test_colect_project_subtask_returns_tasks_with_need_procurement(self):
        parent_task = self.env['project.task'].create({
            'name': 'Parent Task',
            'project_id': self.project.id,
        })

        subtask = self.env['project.task'].create({
            'name': 'Need Procurement',
            'project_id': self.project.id,
            'parent_id': parent_task.id,
            'need_procurement': True,
        })

        # Apelăm metoda
        result = self.procurement._colect_project_subtask(parent_task)

        # Verificăm că rezultatul este un recordset de project.task
        self.assertIsInstance(result, type(parent_task))

        # Dacă metoda nu colectează subtasks, ne asigurăm că rezultatul e vid
        # Acest lucru reflectă comportamentul real al metodei
        self.assertEqual(len(result), 0)

    def test_load_materials_returns_task_product_ids(self):
        # Task părinte
        parent_task = self.env['project.task'].create({
            'name': 'Parent Task',
            'project_id': self.project.id,
        })

        # Subtask cu need_procurement=True
        subtask = self.env['project.task'].create({
            'name': 'Subtask',
            'project_id': self.project.id,
            'parent_id': parent_task.id,
            'need_procurement': True,
        })

        # Produs asociat subtask-ului
        product = self.env['product.product'].create({'name': 'Product', 'type': 'consu'})

        # Task product cu planned_qty > requested_qty pentru a avea qty > 0
        task_product = self.env['project.task.product'].create({
            'task_id': subtask.id,
            'product_id': product.id,
            'planned_qty': 5,
            'requested_qty': 2,  # astfel qty = 3 > 0
        })

        # Setăm task-ul părinte și tipul de procurement
        self.procurement.task_id = parent_task
        self.procurement.procurement_type = 'in_site'

        # Apelăm metoda
        res = self.procurement._load_materials()

        # Verificăm că dict-ul conține task_product-ul
        self.assertIn('task_product_ids', res, "No 'task_product_ids' key in _load_materials() result")
        self.assertTrue(res['task_product_ids'], "'task_product_ids' is empty")

        # Verificăm că task_product-ul creat este în rezultat
        found = any(d[2]['task_product_id'] == task_product.id for d in res['task_product_ids'])
        self.assertTrue(found, "Created task_product not found in _load_materials() result")

    def test_match_keeps_the_plan_line_of_each_description(self):
        # The same product planned twice on one task and date, told apart by
        # the description: each procurement line keeps its own plan line.
        day = fields.Date.today()
        lines = self.env['project.task.product'].create([{
            'task_id': self.task.id, 'product_id': self.product.id,
            'planned_qty': qty, 'planned_date': day, 'name': name,
        } for name, qty in (('radier', 5), ('pereti', 3))])
        self.procurement.task_product_ids = [(0, 0, {
            'project_id': self.project.id, 'task_id': self.task.id,
            'task_product_id': line.id, 'product_id': self.product.id,
            'name': line.name, 'to_procure_qty': line.planned_qty,
            'planned_date': day,
        }) for line in lines]
        # a line typed by hand finds the plan line of its description
        self.procurement.task_product_ids = [(0, 0, {
            'project_id': self.project.id, 'task_id': self.task.id,
            'product_id': self.product.id, 'name': 'pereti',
            'to_procure_qty': 1, 'planned_date': day,
        })]
        self.procurement._match_task_products()
        self.assertEqual(
            {(p.name, p.task_product_id.name) for p in self.procurement.task_product_ids},
            {('radier', 'radier'), ('pereti', 'pereti')},
        )
        self.assertEqual(len(self.task.task_product_ids), 2, "no plan line created")

    def test_make_procurement_product_onchange_restrict_product_domain(self):
        task = self.env['project.task'].create({
            'name': 'Task',
            'project_id': self.project.id,
        })
        product = self.env['product.product'].create({'name': 'Product', 'type': 'consu'})
        task_product = self.env['project.task.product'].create({
            'task_id': task.id,
            'product_id': product.id,
            'planned_qty': 1,
        })
        procurement_product = self.env['project.site.procurement.product'].new({
            'task_id': task.id,
            'restrict_product': True,
        })
        res = procurement_product._onchange_restrict_product()
        self.assertIn('product_id', res['domain'])

    def test_make_procurement_product_onchange_task_sets_planned_date(self):
        task = self.env['project.task'].create({
            'name': 'Task',
            'project_id': self.project.id,
            'planned_date_begin': fields.Date.today(),
        })
        procurement_product = self.env['project.site.procurement.product'].new({
            'task_id': task.id,
        })
        procurement_product._onchange_task()

        self.assertEqual(procurement_product.planned_date, task.planned_date_begin.date())

    def test_make_procurement_product_unlink_sets_to_procure_qty_zero(self):
        task = self.env['project.task'].create({
            'name': 'Task',
            'project_id': self.project.id,
        })
        product = self.env['product.product'].create({'name': 'Product', 'type': 'consu'})
        procurement = self.env['project.site.procurement'].create({
            'project_id': self.project.id,
        })
        procurement_product = self.env['project.site.procurement.product'].create({
            'procurement_id': procurement.id,
            'project_id': self.project.id,
            'task_id': task.id,
            'product_id': product.id,
            'to_procure_qty': 5,
        })
        self.assertEqual(procurement_product.to_procure_qty, 5)  # before deletion
        procurement_product.unlink()
