from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

class ProjectCashflowBudgetLine(models.Model):
    _inherit = 'project.cashflow.budget.line'
    _description = 'Linii de Buget Detaliate'

    # Indexate: calculele de mai jos își caută liniile după aceste legături.
    task_id = fields.Many2one(index=True)
    task_product_id = fields.Many2one('project.task.product', copy=False, ondelete='cascade',
                                      index='btree_not_null')
    # Linia unei resurse de sarcină urmează data și costul planificat al
    # resursei; o linie manuală le păstrează pe cele introduse.
    date = fields.Date(compute='_compute_date', store=True, readonly=False)
    amount = fields.Monetary(compute='_compute_amount', store=True, readonly=False)

    def _resource_line(self):
        """Resursa de sarcină oglindită de linie; gol pentru o linie manuală.
        Fiecare modul de resursă își adaugă legătura."""
        self.ensure_one()
        return self.task_product_id

    @api.depends('task_product_id.planned_date', 'task_id.planned_date_begin', 'task_id.date_deadline')
    def _compute_date(self):
        for line in self:
            resource = line._resource_line()
            date = resource and resource._cashflow_date()
            if date:
                line.date = date

    @api.depends('task_product_id.material_planned_cost')
    def _compute_amount(self):
        for line in self:
            resource = line._resource_line()
            if resource:
                line.amount = resource._cashflow_amount()

    def _release_cashflow_notifications(self):
        """Pentru migrare, când ``project_cash_flow_notification`` e instalat.

        Liniile redatate țin încă activitatea de notificare făcută pentru data
        veche (ziua modificării). Cele a căror notificare nu e încă scadentă
        la noua dată o pierd, ca cron-ul să le notifice din nou la timp;
        activitatea rămasă fără linii se șterge (dacă nu e încheiată), iar
        nota celorlalte se recalculează. Liniile redatate în trecut rămân pe
        activitatea existentă, ca să nu apară activități restante noi.
        """
        if 'cashflow_notification_activity_id' not in self._fields:
            return
        today = fields.Date.context_today(self)
        early = self.filtered(lambda line: line.cashflow_notification_activity_id and (
            line.date - relativedelta(days=line.project_id.cashflow_notification_days) > today))
        activities = early.cashflow_notification_activity_id
        early.cashflow_notification_activity_id = False
        for activity in activities.filtered('active'):
            remaining = self.search([('cashflow_notification_activity_id', '=', activity.id)])
            if remaining:
                activity.note = remaining._cashflow_notification_note(remaining)
            else:
                activity.unlink()
