from odoo import models, api, fields


class ProjectMilestone(models.Model):
    _inherit='project.milestone'

    budget_line_ids = fields.One2many('project.cashflow.budget.line', 'milestone_id')
    invoice_dates = fields.Char(compute='_compute_invoice_dates')

    @api.model_create_multi
    def create(self, vals_list):
        milestones = super().create(vals_list)

        budget_vals = []
        for milestone in milestones:
            date = milestone.deadline or milestone.sale_line_id.order_id.validity_date
            # Data e obligatorie pe linia de buget: fără ea, nu se planifică.
            if not date:
                continue
            budget_vals.append({
                'name': milestone.name,
                'milestone_id': milestone.id,
                'project_id': milestone.project_id.id,
                'date': date,
                'category': 'other',
                'amount': milestone._get_cashflow_amount(),
                'type': 'income',
            })
        self.env['project.cashflow.budget.line'].create(budget_vals)

        return milestones

    def _get_cashflow_amount(self):
        """Venitul planificat al jalonului, în moneda proiectului.

        Cota jalonului (`quantity_percentage`) din subtotalul liniei de
        vânzare, convertită din moneda comenzii la cursul din data comenzii:
        planul rămâne la cursul de la încărcare.
        """
        self.ensure_one()
        sale_line = self.sale_line_id
        if not sale_line:
            return 0.0
        order = sale_line.order_id
        project = self.project_id
        return sale_line.currency_id._convert(
            sale_line.price_subtotal * self.quantity_percentage,
            project.currency_id,
            project.company_id or order.company_id,
            order.date_order.date(),
        )

    @api.depends('budget_line_ids', 'budget_line_ids.date')
    def _compute_invoice_dates(self):
        for milestone in self:
            milestone.invoice_dates = '\n'.join(
                line.date.strftime("%d/%m/%Y")
                for line in milestone.budget_line_ids if line.date
            )
