from odoo import models, fields, api, _
from odoo.exceptions import UserError
import base64


class ContractContractSendBatchWizard(models.TransientModel):
    _name = 'contract.contract.send.batch.wizard'
    _description = 'Contract Send Batch Wizard'

    contract_ids = fields.Many2many(
        comodel_name='smart.contract',
        string='Contracts',
        required=True,
    )
    template_id = fields.Many2one(
        'mail.template',
        string='Email template',
        domain="[('model', '=', 'smart.contract')]",
        default=lambda self: self.env.ref(
            'smart_contract.mail_template_smart_contract',
            raise_if_not_found=False,
        ),
    )
    summary = fields.Html(compute='_compute_summary')
    contracts_without_email = fields.Many2many(
        'smart.contract',
        compute='_compute_summary',
    )

    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if 'contract_ids' in fields_list and not res.get('contract_ids'):
            res['contract_ids'] = [(6, 0, self.env.context.get('active_ids', []))]
        return res

    @api.depends('contract_ids')
    def _compute_summary(self):
        for w in self:
            lines = []
            no_mail = self.env['smart.contract']
            for c in w.contract_ids:
                partner = c.partner_id
                if partner and partner.email:
                    lines.append(
                        f'<li>{c.name} → {partner.display_name} '
                        f'&lt;{partner.email}&gt;</li>'
                    )
                else:
                    no_mail |= c
                    lines.append(
                        f'<li class="text-warning">{c.name} → '
                        f'{partner.display_name or "?"} (fără email)</li>'
                    )
            w.summary = f'<ul>{"".join(lines)}</ul>' if lines else ''
            w.contracts_without_email = no_mail

    def _get_or_build_attachment(self, contract):
        name = f'{contract.name}.pdf'
        existing = self.env['ir.attachment'].search([
            ('res_model', '=', 'smart.contract'),
            ('res_id', '=', contract.id),
            ('name', '=', name),
        ], limit=1)
        if existing:
            return existing

        pdf = self.env['ir.actions.report']._render_qweb_pdf(
            'smart_contract.smart_contract_pdf_report', contract.id,
        )
        return self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'datas': base64.b64encode(pdf[0]),
            'res_model': 'smart.contract',
            'res_id': contract.id,
            'mimetype': 'application/pdf',
        })

    def action_send_batch(self):
        self.ensure_one()
        if not self.template_id:
            raise UserError(_("Selectează un template de email."))

        sent = self.env['smart.contract']
        for contract in self.contract_ids:
            partner = contract.partner_id
            if not partner or not partner.email:
                continue

            attachment = self._get_or_build_attachment(contract)

            subject = self.template_id.sudo()._render_field(
                'subject', contract.ids,
            )[contract.id]
            body = self.template_id.sudo()._render_field(
                'body_html', contract.ids,
            )[contract.id]

            contract.message_post(
                body=body,
                subject=subject,
                partner_ids=partner.ids,
                attachment_ids=attachment.ids,
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )
            sent |= contract

        return {'type': 'ir.actions.act_window_close'}