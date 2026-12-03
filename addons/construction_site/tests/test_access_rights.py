# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import Form, TransactionCase, new_test_user, tagged
from odoo.tools.safe_eval import safe_eval

ADMIN = ("account.group_account_manager", "stock.group_stock_manager", "purchase.group_purchase_manager")
TIMESHEET = ("hr_timesheet.group_hr_timesheet_user",)
# roluri de proiect, fara contabilitate: matricea pe care se verifica formularele
PROJECT_ROLES = {
    "proiect": (),
    "proiect_pontaj": TIMESHEET,
    "angajat_santier": TIMESHEET + ("construction_site.group_construction_employee",),
    "sef_echipa": TIMESHEET + ("construction_site.group_construction_team_leader",),
    "stoc": TIMESHEET + ("stock.group_stock_user",),
}


@tagged("post_install", "-at_install")
class TestAccessRights(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.category = cls.env['project.category'].create({
            'name': 'Rights Category',
            'project_sequence_id': cls.env['ir.sequence'].create({'name': 'Rights Seq'}).id,
        })
        cls.supply_warehouse = cls.env['stock.warehouse'].create({'name': 'Rights Supply', 'code': 'RSW'})
        cls.project = cls.env['project.project'].create({
            'name': 'Rights Site',
            'is_construction_site': True,
            'category_id': cls.category.id,
            'supply_warehouse_id': cls.supply_warehouse.id,
            'consume_loc_id': cls.env['stock.location'].create({'name': 'Rights Consume', 'usage': 'production'}).id,
            'consume_type_id': cls.env['stock.picking.type'].create({
                'name': 'Rights Consume', 'sequence_code': 'RCONS', 'code': 'internal',
            }).id,
        })
        cls.task = cls.env['project.task'].create({'name': 'Rights Task', 'project_id': cls.project.id})
        # angajat de santier: proiecte, fara vanzari, stoc, achizitii sau contabilitate
        cls.employee = new_test_user(
            cls.env, login='site_employee',
            groups='base.group_user,project.group_project_user,construction_site.group_construction_employee')
        cls.executor = new_test_user(
            cls.env, login='site_executor',
            groups='base.group_user,project.group_project_user,construction_site.group_construction_team_leader')
        cls.manager = new_test_user(
            cls.env, login='site_manager',
            groups='base.group_user,project.group_project_manager,construction_site.group_construction_manager')

    def test_site_roles_imply_no_admin(self):
        for user in (self.executor, self.manager):
            for xmlid in ADMIN:
                self.assertFalse(user.has_group(xmlid), f"{user.login} mosteneste {xmlid}")

    def test_employee_reads_site_indicators(self):
        """Indicatorii din formular nu cer drepturi de stoc, achizitii sau vanzari."""
        task = self.task.with_user(self.employee)
        task.read(['need_procurement', 'need_consume', 'need_invoice', 'procurement_count',
                   'delivery_count', 'purchase_count', 'invoice_count'])
        self.project.with_user(self.employee).read(
            ['need_procurement', 'need_consume', 'procurement_count', 'to_consume', 'to_invoice'])

    def test_generate_warehouse_rights(self):
        with self.assertRaises(AccessError):
            self.project.with_user(self.executor).createLogistic()
        self.project.with_user(self.manager).createLogistic()
        self.assertTrue(self.project.warehouse_id.buy_to_resupply)

    def test_purchaser_adds_task_product_without_cash_flow_rights(self):
        purchaser = new_test_user(self.env, login='rights_purchaser', groups='base.group_user,purchase.group_purchase_user')
        product = self.env['product.product'].create({'name': 'Rights Material', 'type': 'consu'})
        line = self.env['project.task.product'].with_user(purchaser).create(
            {'task_id': self.task.id, 'product_id': product.id, 'planned_qty': 2})
        budget_line = line.sudo().budget_line_id
        self.assertTrue(budget_line)
        line.with_user(purchaser).planned_qty = 3
        # și o șterge: linia de cash flow pleacă odată cu ea, fără drepturi pe cash flow
        line.with_user(purchaser).unlink()
        self.assertFalse(line.exists())
        self.assertFalse(budget_line.exists())

    def test_tasks_button_follows_standard(self):
        """Butonul standard Sarcini, pe orice proiect si fara drept de stoc: utilizatorul de
        proiect deschide formularul, vede butonul si, prin el, sarcina alocata lui."""
        ordinary = self.env['project.project'].create({'name': 'Rights Ordinary'})
        for role, groups in PROJECT_ROLES.items():
            user = new_test_user(self.env, login=f'rights_{role}',
                                 groups=','.join(('base.group_user', 'project.group_project_user') + groups))
            for project in (self.project, ordinary):
                task = self.env['project.task'].create(
                    {'name': f'{role} task', 'project_id': project.id, 'user_ids': [Command.link(user.id)]})
                project = project.with_user(user)
                with self.subTest(role=role, project=project.name):
                    Form(project)
                    arch = etree.fromstring(project.get_views([(False, 'form')])['views']['form']['arch'])
                    buttons = arch.xpath("//button[@name='action_view_tasks']")
                    self.assertEqual(len(buttons), 1)
                    self.assertFalse(buttons[0].get('invisible'))
                    action = project.action_view_tasks()
                    tasks = self.env['project.task'].with_user(user).with_context(action['context']).search(
                        safe_eval(action['domain'], {'active_id': project.id}))
                    self.assertIn(task, tasks)
