from odoo import models, fields, api, tools


class ContractContractSendWizard(models.TransientModel):
    _name = 'contract.contract.send.wizard'
    _inherit = ['mail.composer.mixin']
    _description = 'Contract Send Wizard'
    
    contract_id = fields.Many2one(comodel_name='smart.contract', required=True)
    mail_partner_ids = fields.Many2many(
        comodel_name='res.partner',
        string="To",
        compute='_compute_mail_partner_ids',
        store=True,
        readonly=False,
    )
    mail_attachments_widget = fields.Json(
        compute='_compute_mail_attachments_widget',
        store=True,
        readonly=False,
    )
    template_id = fields.Many2one(
        'mail.template',
        string='Template email',
        domain="[('model', '=', 'smart.contract')]",
        compute='_compute_template_id',
    )
    
    def default_get(self, fields):
        results = super().default_get(fields)

        if 'contract_id' in fields and 'contract_id' not in results:
            contract_id = self.env.context.get('active_id')
            results['contract_id'] = contract_id
            
        return results
    
    @api.depends('contract_id')
    def _compute_template_id(self):
        for wizard in self:
            wizard.template_id = self.env.ref('smart_contract.mail_template_smart_contract')
    
    # `@api.depends` OBLIGATORIU: campul e `store=True`, iar un calcul stocat
    # fara dependente nu se declanseaza NICIODATA. Coloana rămânea la valoarea
    # din baza, iar un `fields.Json` necompletat se citeste `False` - deci
    # `mail_attachments_widget` era `False`, nu o lista:
    #   TypeError: object of type 'bool' has no len()
    # Efectul nu era doar in teste: fara widget, expeditorul nu vedea nici
    # PDF-ul existent, nici placeholder-ul, iar `action_send_and_print` itera
    # peste `self.mail_attachments_widget or []`, adica peste nimic - deci nu
    # se atasa niciun document la mesaj.
    @api.depends('contract_id')
    def _compute_mail_attachments_widget(self):
        for w in self:
            contract = w.contract_id
            if not contract:
                w.mail_attachments_widget = []
                continue
            name = contract._report_attachment_name()
            # A PDF generated for an earlier send is offered again only while it
            # still matches the contract. Once the contract or one of its
            # annexes has been edited, a placeholder is shown instead so
            # action_send_and_print renders a fresh PDF and the recipient gets
            # the current content rather than the previously sent copy.
            existing = contract._find_current_report_attachment()

            if existing:
                w.mail_attachments_widget = [{
                    'id': existing.id,
                    'name': existing.name,
                    'mimetype': existing.mimetype,
                }]
            else:
                w.mail_attachments_widget = [{
                    'id': f'placeholder_{name}',
                    'name': name,
                    'mimetype': 'application/pdf',
                    'placeholder': True,
                }]

    @api.depends('template_id', 'lang')
    def _compute_subject(self):
        for wizard in self:
            wizard.subject = False
            if wizard.template_id:
                wizard.subject = self._get_default_mail_subject(
                    wizard.contract_id, wizard.template_id, wizard.lang,
                )

    @api.depends('template_id', 'lang')
    def _compute_body(self):
        for wizard in self:
            wizard.body = False
            if wizard.template_id:
                wizard.body = self._get_default_mail_body(
                    wizard.contract_id, wizard.template_id, wizard.lang,
                )

    @api.depends('template_id', 'lang')
    def _compute_mail_partner_ids(self):
        for wizard in self:
            commercial_partner = wizard.contract_id.partner_id
            wizard.mail_partner_ids = commercial_partner if commercial_partner.email else False
            if wizard.template_id:
                wizard.mail_partner_ids = self._get_default_mail_partner_ids(
                    wizard.contract_id, wizard.template_id, wizard.lang,
                )

    def _get_default_mail_partner_ids(self, contract, mail_template, mail_lang):
        partners = self.env['res.partner'].with_company(contract.company_id)
        
        if mail_template.use_default_to:
            defaults = contract._message_get_default_recipients()[contract.id]
            email_cc = defaults['email_cc']
            email_to = defaults['email_to']
            partners |= partners.browse(defaults['partner_ids'])
        else:
            if mail_template.email_cc:
                email_cc = self._get_mail_default_field_value_from_template(
                    mail_template, mail_lang, contract, 'email_cc',
                )
            else:
                email_cc = ''
            if mail_template.email_to:
                email_to = self._get_mail_default_field_value_from_template(
                    mail_template, mail_lang, contract, 'email_to',
                )
            else:
                email_to = ''
        
        partners |= contract._partner_find_from_emails_single(
            tools.email_split(email_cc or '') + tools.email_split(email_to or ''),
            no_create=False,
        )
        
        if not mail_template.use_default_to and mail_template.partner_to:
            partner_to = self._get_mail_default_field_value_from_template(
                mail_template, mail_lang, contract, 'partner_to',
            )
            partner_ids = mail_template._parse_partner_to(partner_to)
            partners |= self.env['res.partner'].sudo().browse(partner_ids).exists()
        
        return partners if self.env.context.get('allow_partners_without_mail') else partners.filtered('email')

    def _get_default_mail_subject(self, contract, mail_template, mail_lang):
        return self._get_mail_default_field_value_from_template(
            mail_template, mail_lang, contract, 'subject',
        )

    def _get_default_mail_body(self, contract, mail_template, mail_lang):
        return self._get_mail_default_field_value_from_template(
            mail_template, mail_lang, contract, 'body_html',
        )

    def _get_mail_default_field_value_from_template(self, mail_template, lang, contract, field, **kwargs):
        if not mail_template or not contract:
            return False
        return mail_template.sudo()\
            .with_context(lang=lang)\
            ._render_field(field, contract.ids, **kwargs)[contract._origin.id]

    def action_send_and_print(self):
        self.ensure_one()
        attachments = self.env['ir.attachment']

        for attch in self.mail_attachments_widget or []:
            if isinstance(attch.get('id'), int) and not attch.get('placeholder'):
                attachments |= self.env['ir.attachment'].browse(attch['id']).exists()
            else:
                # Placeholder: the contract PDF still has to be produced. It is
                # rendered now, from the current content of the contract and of
                # its annexes.
                attachments |= self.contract_id._get_report_attachment()
        
        self.contract_id.message_post(
            body=self.body or '',
            subject=self.subject,
            partner_ids=self.mail_partner_ids.ids,
            attachment_ids=attachments.ids,
            message_type='comment',
            subtype_xmlid='mail.mt_comment',
        )
            
        return {'type': 'ir.actions.act_window_close'}
    
    @api.depends('template_id', 'contract_id')
    def _compute_lang(self):
        for wizard in self:
            wizard.lang = False
            if wizard.template_id and wizard.contract_id:
                wizard.lang = self._get_default_mail_lang(
                    wizard.contract_id, wizard.template_id,
                )

    def _get_default_mail_lang(self, contract, mail_template):
        if not mail_template or not mail_template.lang or not contract:
            return False
        rendered = mail_template.sudo()._render_lang(contract.ids)
        return rendered.get(contract._origin.id) or False