from odoo import fields, models, _
from odoo.exceptions import UserError

class ChangeProjectCurrencyPreviewLine(models.TransientModel):
    _name = "project.change.currency.preview.line"
    _description = "Change Project Currency Preview Line"

    wizard_id = fields.Many2one("project.change.currency.wizard", required=True, ondelete="cascade")

    task_id = fields.Many2one("project.task", required=True, ondelete="cascade")
    task_name = fields.Char()
    # Repeated on every row for the task, same as task_name/task_id above:
    # the rate/date this task's conversions were actually rated at.
    exchange_rate = fields.Float(digits=(16, 6))
    rate_date = fields.Date()
    # res.currency._get_rates picks the latest rate *on or before* rate_date,
    # not an exact match -- so the rate actually applied can be dated
    # earlier than rate_date. This is that real date, see _resolve_rate_date.
    actual_rate_date = fields.Date()
    field_name = fields.Char()
    before_amount = fields.Monetary(currency_field="before_currency_id")
    before_currency_id = fields.Many2one("res.currency")
    after_amount = fields.Monetary(currency_field="after_currency_id")
    after_currency_id = fields.Many2one("res.currency")
    # Only set on the Planned Profit row: revenue and cost are converted
    # separately then summed, which can round differently than converting
    # their already-summed total directly -- this is that discrepancy.
    rounding_diff = fields.Monetary(currency_field="after_currency_id")

    category = fields.Char()
    category_label = fields.Char()
    item_name = fields.Char()
    item_qty = fields.Float()
    before_unit_cost = fields.Monetary(currency_field="before_currency_id")
    after_unit_cost = fields.Monetary(currency_field="after_currency_id")
    before_total_cost = fields.Monetary(currency_field="before_currency_id")
    after_total_cost = fields.Monetary(currency_field="after_currency_id")

    
class ChangeProjectCurrencyWizard(models.TransientModel):
    _name = "project.change.currency.wizard"
    _description = "Change Project Currency"

    project_id = fields.Many2one("project.project", required=True)
    task_ids = fields.One2many('project.task', 'project_id', string='Tasks')
    current_currency_id = fields.Many2one(
        related="project_id.currency_id", string="Current Currency", readonly=True
    )
    new_currency_id = fields.Many2one("res.currency", string="New Currency", required=True)
    preview_lines = fields.One2many("project.change.currency.preview.line", "wizard_id")

    state = fields.Selection([("select", "Select"), ("preview", "Preview")], default="select")

   
    total_planned_revenue_before = fields.Monetary(currency_field="current_currency_id")
    total_planned_revenue_after = fields.Monetary(currency_field="new_currency_id")
    total_planned_expense_before = fields.Monetary(currency_field="current_currency_id")
    total_planned_expense_after = fields.Monetary(currency_field="new_currency_id")
    project_exchange_rate = fields.Float(digits=(16, 6))
    project_rate_date = fields.Date()
    project_actual_rate_date = fields.Date()
   
    total_planned_revenue_rounding_diff = fields.Monetary(currency_field="new_currency_id")
    total_planned_expense_rounding_diff = fields.Monetary(currency_field="new_currency_id")

    def action_preview(self):
        self.ensure_one()
        if self.new_currency_id == self.project_id.currency_id:
            raise UserError(_("Same currency."))

        self.preview_lines.unlink()
        company = self.project_id.company_id

        main_tasks = self.env['project.task'].search([
            ('project_id', '=', self.project_id.id),
            ('parent_id', '=', False),
        ])

        for task in main_tasks:
            from_currency = task.currency_id
            totals = task._currency_change_task_totals(from_currency, self.new_currency_id)
            planned_date = totals['date']
            exchange_rate = self.env['res.currency']._get_conversion_rate(
                from_currency, self.new_currency_id, company, planned_date,
            )
            actual_rate_date = self.env['res.currency']._resolve_conversion_rate_date(
                from_currency, self.new_currency_id, company, planned_date,
            )

            field_labels = task.fields_get(['planned_revenue', 'planned_cost'], attributes=['string'])
            revenue_before, revenue_after = totals['revenue']
            cost_before, cost_after = totals['cost']
            profit_before, profit_after, profit_rounding_diff = totals['profit']
            rows = (
                (field_labels['planned_revenue']['string'], revenue_before, revenue_after, 0.0),
                (field_labels['planned_cost']['string'], cost_before, cost_after, 0.0),
                (_("Planned Profit"), profit_before, profit_after, profit_rounding_diff),
            )
            for label, before_amount, after_amount, rounding_diff in rows:
                self.env['project.change.currency.preview.line'].create({
                    'wizard_id': self.id,
                    'task_id': task.id,
                    'task_name': task.name,
                    'exchange_rate': exchange_rate,
                    'rate_date': planned_date,
                    'actual_rate_date': actual_rate_date,
                    'field_name': label,
                    'before_amount': before_amount,
                    'before_currency_id': from_currency.id,
                    'after_amount': after_amount,
                    'after_currency_id': self.new_currency_id.id,
                    # 'rounding_diff': rounding_diff,
                })

            for descriptor in task._get_currency_preview_categories():
                lines = task[descriptor['line_field']]
                total_cost_field = lines._preview_total_cost_field
                top_line = max(lines, key=lambda l: abs(l[total_cost_field]), default=None)
                if not top_line or not top_line[total_cost_field]:
                    continue

                before_unit_cost = top_line[top_line._preview_unit_cost_field]
                before_total_cost = top_line[total_cost_field]
                after_unit_cost = from_currency._convert(
                    before_unit_cost, self.new_currency_id, company, top_line._conversion_date,
                )
                after_total_cost = from_currency._convert(
                    before_total_cost, self.new_currency_id, company, top_line._conversion_date,
                )
                self.env['project.change.currency.preview.line'].create({
                    'wizard_id': self.id,
                    'task_id': task.id,
                    'task_name': task.name,
                    'exchange_rate': exchange_rate,
                    'rate_date': planned_date,
                    'actual_rate_date': actual_rate_date,
                    'category': descriptor['category'],
                    'category_label': descriptor['label'],
                    'item_name': top_line._preview_item_name(),
                    'item_qty': top_line[top_line._preview_qty_field],
                    'before_unit_cost': before_unit_cost,
                    'after_unit_cost': after_unit_cost,
                    'before_total_cost': before_total_cost,
                    'after_total_cost': after_total_cost,
                    'before_currency_id': from_currency.id,
                    'after_currency_id': self.new_currency_id.id,
                })
   
        self._set_project_fields()

        self.state = "preview"
        return {
            "type": "ir.actions.act_window",
            "name": _("Preview Currency Changes (1 %(from_currency)s = %(rate).4f %(to_currency)s)") % {
                'from_currency': self.current_currency_id.name,
                'rate': self.project_exchange_rate,
                'to_currency': self.new_currency_id.name,
            },
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def _set_project_fields(self):
        company = self.project_id.company_id
        Currency = self.env['res.currency']

        totals = self.project_id._currency_change_project_totals(self.project_id.currency_id, self.new_currency_id)
        date = totals['date']
        self.project_rate_date = date
        self.project_exchange_rate = Currency._get_conversion_rate(
            self.project_id.currency_id, self.new_currency_id, company, date,
        )
        self.project_actual_rate_date = Currency._resolve_conversion_rate_date(
            self.project_id.currency_id, self.new_currency_id, company, date,
        )

        for field in ("total_planned_revenue", "total_planned_expense"):
            before, after, rounding_diff = totals[field]
            self[f"{field}_before"] = before
            self[f"{field}_after"] = after
            # self[f"{field}_rounding_diff"] = rounding_diff

    def action_confirm(self):
        self.ensure_one()
        self.project_id.update_currency(new_currency_id=self.new_currency_id.id)
        return {"type": "ir.actions.act_window_close"}   
