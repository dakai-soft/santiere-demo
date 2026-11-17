from odoo import api, fields, models, _


class MakeInvoice(models.Model):
    _inherit = "project.site.invoice"

    def _createInvLines(self):
        res = super(MakeInvoice, self)._createInvLines()
        self_sudo = self.sudo()
        ptime_id = self_sudo.env.ref('sale_timesheet.time_product_product_template')
        if self.invoicing_type=='detailed':
            for task in self.task_ids:
                if task.task_employee_ids:
                    res += [(0, 0, {'name': _('Employee %s') % task.name, 'display_type':'line_section'})]
                    res += [
                    (0, 0, {
                        'name': " ".join([str(p.effective_hours), _("hours"), "-", task.name]),
                        'price_unit': abs(p.sudo().hourly_cost),
                        'quantity': p.effective_hours,
                        'product_id': ptime_id and ptime_id.id or None,
                        'product_uom_id': ptime_id and ptime_id.uom_id.id or None,
                        'tax_ids': [(6, 0, self._get_line_taxes())],
                        'task_id': task.id,
                        'analytic_distribution': {self.project_id.account_id.id: 100} if self.project_id.account_id else False,
                    }) for p in task.task_employee_ids]
        return res
