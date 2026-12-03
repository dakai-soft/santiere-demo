# Copyright 2022 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/16.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _
import base64
from odoo.tools import get_lang

from odoo.exceptions import UserError


class Task(models.Model):
    _name = 'project.task'
    _inherit = "project.task"

    task_subcontracting_ids = fields.One2many(
        "project.task.subcontracting", "task_id", string="Subcontracting", copy=True,
    )

    contract_id = fields.Many2one("smart.contract", "Contract")
    purchase_order_created = fields.Boolean("Purchase Order Created", default=False)
    subcontracting_planned_cost = fields.Monetary(
        compute="_compute_subcontracting_cost", string="Subcontracting Planned Cost", store=True
    )
    subcontracting_cost = fields.Monetary(
        compute="_compute_subcontracting_cost", string="Subcontracting Cost", store=True
    )
    subcontracting_planned_cost_company = fields.Monetary(
        compute="_compute_subcontracting_cost", currency_field="company_currency_id", store=True
    )
    subcontracting_cost_company = fields.Monetary(
        compute="_compute_subcontracting_cost", currency_field="company_currency_id", store=True
    )
    subcontracting_ok = fields.Boolean("Subcontracting")
    create_contract = fields.Boolean('Create contract')

    def _convert_related_currency_lines(self):
        super()._convert_related_currency_lines()
        for subcontracting in self.task_subcontracting_ids:
            subcontracting.convert_all_prices()

    def _get_currency_preview_categories(self):
        categories = super()._get_currency_preview_categories()
        categories.append({
            'category': 'subcontracting',
            'label': _("Subcontracting"),
            'line_field': 'task_subcontracting_ids',
        })
        return categories

    def _compute_planned_subcontracting_cost(self):
        subcontracting_planned_cost = subcontracting_cost = 0
        subcontracting_planned_cost_company = subcontracting_cost_company = 0
        for subcontracting in self.task_subcontracting_ids:
            subcontracting_planned_cost += subcontracting.planned_cost
            subcontracting_cost += subcontracting.effective_cost
            subcontracting_planned_cost_company += subcontracting.planned_cost_company
            subcontracting_cost_company += subcontracting.effective_cost_company
        return (subcontracting_planned_cost, subcontracting_cost,
                subcontracting_planned_cost_company, subcontracting_cost_company)

    @api.depends("task_subcontracting_ids", "task_subcontracting_ids.planned_cost", "task_subcontracting_ids.effective_cost",
                 "task_subcontracting_ids.planned_cost_company", "task_subcontracting_ids.effective_cost_company")
    def _compute_subcontracting_cost(self):
        for task in self:
            (subcontracting_planned_cost, subcontracting_cost,
             subcontracting_planned_cost_company, subcontracting_cost_company) = task._compute_planned_subcontracting_cost()
            task.subcontracting_planned_cost = subcontracting_planned_cost
            task.subcontracting_cost = subcontracting_cost
            task.subcontracting_planned_cost_company = subcontracting_planned_cost_company
            task.subcontracting_cost_company = subcontracting_cost_company
            task._compute_total_cost()

    def _sumCost(self):
        cost = super(Task, self)._sumCost()
        cost += self.subcontracting_cost
        return cost

    def _sumPlannedCost(self):
        planned_cost = super(Task, self)._sumPlannedCost()
        planned_cost += self.subcontracting_planned_cost
        return planned_cost

    def _sumCost_company(self):
        return super(Task, self)._sumCost_company() + self.subcontracting_cost_company

    def _sumPlannedCost_company(self):
        return super(Task, self)._sumPlannedCost_company() + self.subcontracting_planned_cost_company

    def _sumSalePrices(self, dType=None):
        res = super(Task, self)._sumSalePrices(dType=dType)
        if dType == 'planned':
            res += sum(self.task_subcontracting_ids.mapped('planned_cost'))
        elif dType == 'reported':
            res += sum(self.task_subcontracting_ids.mapped('effective_cost'))
        return res

    def action_create_contract(self):
        total_effective_cost = sum(abs(line.effective_cost) for line in self.task_subcontracting_ids)
        values = {
            'partner_id': self.partner_id.id,
            'document_type': 'contract',
            'valoare_fixa': total_effective_cost,
        }
        self.contract_id = self.env['smart.contract'].create(values)
        # Valoarea implicită a numelui din smart_contract nu se aplică la
        # create; fără set_name() contractul (și PDF-ul) rămân fără nume.
        if not self.contract_id.name:
            self.contract_id.set_name()
        self.action_add_attachment()

    def action_open_smart_contract(self):
        self.ensure_one()
        action = self.env.ref('smart_contract.action_smart_contract').read()[0]
        action['domain'] = [('id', '=', self.contract_id.id)]
        return action


    def action_add_attachment(self):
        pdf = self.env['ir.actions.report']._render_qweb_pdf("smart_contract.smart_contract_pdf_report", self.contract_id.id)
        b64_pdf = base64.b64encode(pdf[0])
        return self.env['ir.attachment'].create({
            'name': f'{self.contract_id.display_name}.pdf',
            'type': 'binary',
            'datas': b64_pdf,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf',
        })

    def create_purchase_order(self):
        if not self.contract_id and self.create_contract:
            self.action_create_contract()

        PurchaseOrder = self.env["purchase.order"]
        PurchaseOrderLine = self.env["purchase.order.line"]

        for task in self:
            if not task.task_subcontracting_ids:
                raise UserError(_("No subcontracting lines found for this task."))

            purchase_order = PurchaseOrder.create({
                "partner_id": task.partner_id.id,
                "date_order": fields.Date.today(),
                "origin": task.name,
                "contract_id": task.contract_id.id,
                "task_id": task.id,
                "picking_type_id": task.project_id.warehouse_id.in_type_id.id
            })

            for line in task.task_subcontracting_ids:
                if line.name:
                    description = line.name
                else:
                    product_ctx = {
                        'seller_id': None,
                        'partner_id': None,
                        'lang': get_lang(self.env, task.partner_id.lang).code
                    }
                    product_lang = line.product_id.with_context(product_ctx)
                    description = line._get_product_purchase_description(product_lang)

                PurchaseOrderLine.create({
                    "task_id": task.id,
                    "order_id": purchase_order.id,
                    "product_id": line.product_id.id,
                    "name": description,
                    "product_qty": line.planned_qty,
                    "price_unit": line.planned_cost_unit,
                    "date_planned": fields.Date.today(),
                    "task_subcontracting_ids": [(6, 0, [line.id])]
                })
            task.purchase_order_created = True  # Set the flag after creating PO
            return {
                "type": "ir.actions.act_window",
                "res_model": "purchase.order",
                "view_mode": "form",
                "res_id": purchase_order.id,
            }

    def action_open_reports_subcontracting(self):
        action = self.sudo().env.ref('construction_site_subcontracting.project_task_subcontracting_report_action').read()[0]
        action.update({'domain': [('project_id', '=', self.project_id.id), '|', ('parent_id', '=', self.project_id.id), ('task_id', '=', self.id)]})
        return action