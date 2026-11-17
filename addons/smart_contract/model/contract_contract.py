# -*- coding: utf-8 -*-
import base64
import json

from odoo import api, fields, models, _, tools
from odoo.exceptions import UserError
from datetime import datetime, date
import re
import logging
from lxml import html as lxml_html
import html
#from numbers import ToArabic, ToRoman
from . import numbers

_logger = logging.getLogger(__name__)

ToArabic, ToRoman = numbers.ToArabic, numbers.ToRoman


class ParsePathError(Exception):
    """Raised when a declarative variable path cannot be safely resolved."""
    pass


class Contract(models.Model):

    _name = "smart.contract"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Smart Contract"


    def _get_date(self):
        return datetime.now().date().strftime("%Y-%m-%d")

    name = fields.Char(string="Name", default=lambda x: x.set_name(), store=True)
    active = fields.Boolean(string="Active", default=True)
    regulation_id = fields.Many2one("smart.contract.regulation", string="Contract Set")
    regulation_adition_id = fields.Many2one("smart.contract.regulation", string="Contract Aditional Set")
    can_change_regulation_adition_id = fields.Boolean(compute="_can_change_regulation_adition_id", default=True)
    partner_id = fields.Many2one(comodel_name="res.partner", string="Customer")
    legal_partner_id = fields.Many2one("res.partner", string="Legal Customer Person")
    company_id = fields.Many2one(comodel_name='res.company', string="Company", required=True, default=lambda self: self.env.company.id)
    #TODO: In client
    #location_id = fields.Many2one(comodel_name="res.partner", string="Locatie client")
    #stock_location_id = fields.Many2one(comodel_name="stock.location", string="Locatie de stoc")
    #create_date = fields.Date(string="Data crearii", default=_get_date, readonly=True)
    data_intocmirii = fields.Date(string="Act Date", readonly=True, default=fields.Datetime.now().strftime("%Y-%m-%d"))
    date_start = fields.Date(string="Start Date")
    date_end = fields.Date(string="End Date")
    val_triger = fields.Float(compute="_computeValues", string="Value for triger o2many", store=True)
    valoare_fixa = fields.Monetary(string="Fixed Value", default=0)
    valoare = fields.Monetary(compute="_computeValues", string="Total Value with VAT", store=True)
    valoare_fara_tva = fields.Monetary(compute="_computeValues", string="Value Amount", store=True)
    currency_id = fields.Many2one(comodel_name="res.currency", string="Currency",
                                  default=lambda x: x.env.user.company_id.currency_id.id, required=True)
    type = fields.Selection([
        ('custommer','Custommer'),
        ('supplier','Supplier'),
        ('undefined', "Undefined")], string="Contract Type", default="custommer", required=True)
    nr_document = fields.Char(string="Document no.", compute="set_name", store=True)
    signed_date = fields.Date(string="Sign Date")
    recive_date = fields.Date(string="Reception Date")
    status = fields.Selection(selection=[("draft", "Draft"),
                                         ('intocmit', "Prepared"),
                                         ("semnat", "Signed"),
                                         ("receptionat", "Received"),
                                         ('anulat', "Terminated")], string="Status", default="draft")
    child_ids = fields.One2many(comodel_name="smart.contract", inverse_name="parent_id", string="Contract Addendums")
    # The parent of a document is always a contract: addendums, notifications,
    # GDPR documents (and any other type added by an add-on module) hang off a
    # contract, never off one another and never off an annex - an annex belongs
    # to its contract through its own link (see ``smart_contract_annex``).
    parent_id = fields.Many2one(comodel_name="smart.contract", string="Contract parent", ondelete="restrict",
                                domain=[('document_type', '=', 'contract')])
    is_child = fields.Boolean()
    document_type = fields.Selection(selection=[("contract", "Contract"),
                                                ("act", "Contract Addendum")],
                                     string="Document Type", default="contract", required=True)
    template_contract_id = fields.Many2one(comodel_name="smart.contract.template", string="Contract Template")
    elemente_ids = fields.One2many(comodel_name="smart.contract.element", inverse_name="contract_rel_id",
                                   string="Articles", copy=True, ondelete="cascade")

    related_object_ids = fields.One2many("smart.contract.related", "contract_id", string="Contract Related Objects", copy=True)
    sale_ids = fields.One2many("sale.order", "contract_id", "Sales")
    purchase_ids = fields.One2many("purchase.order", "contract_id", "Purchase")
    variable_count = fields.Integer("Variable Count", compute="_countVariable", help="""
        Declarative variables are <span class="sc-var" ...> tags carrying data-* attributes:
        - data-name="contract.<path>" or "contract.<method>()" -> pull (read-only)
        - data-name="attrelation.<key>" -> contract-level KV
        - data-name="localrelation.<key>" -> element-level KV
        """)
    variable_unresolved_count = fields.Integer(
        "Unresolved Variables", compute="_compute_variable_status",
        help="Number of variables that could not be resolved on the last parse.")
    variable_status_json = fields.Text(
        "Variable Status (JSON)", compute="_compute_variable_status",
        help="Per-element parse status of the last parse (transient).")
    related_data_ids = fields.One2many("smart.contract.related.data", "contract_id",string="Related Data", copy=True)
    execution_ids = fields.One2many("smart.contract.execution", "contract_id", string="Contract Execution", copy=True)
    user_id = fields.Many2one(comodel_name='res.users', string='Responsible', index=True,
                              default=lambda self: self.env.user)
    create_date_only = fields.Date(string="Creation Date Only", compute='_compute_create_date_only', store=True)
    contract_type = fields.Selection([
        ('sale', 'Sales'),
        ('purchase', 'Purchase'),
        ('additional', 'Additional'),
    ], string="Contract Type", required=True, default='additional')

    payment_term_id = fields.Many2one(
        'account.payment.term',
        string='Payment Term',
    )
    
    def action_contract_sent(self):
        return {
            'name': 'Send',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'contract.contract.send.wizard',
            'target': 'new',
            'context': {
                'active_model': 'smart.contract',
                'active_id': self.id,
                'subject': self.name,
            },
        }
        
    def action_contract_sent_batch(self):
        return {
            'name': _('Send Contracts'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'contract.contract.send.batch.wizard',
            'target': 'new',
            'context': {
                'active_model': 'smart.contract',
                'active_ids': self.ids,
            },
        }

    @api.depends('create_date')
    def _compute_create_date_only(self):
        for record in self:
            if record.create_date:
                record.create_date_only = record.create_date.date()

    def getDatas(self, keys=[], domain=[]):
        self.ensure_one()
        return self.related_data_ids.getDatas(keys=keys, domain=domain)


    def drop(self, obj):
        for s in self:
            s.execution_ids.drop(obj)


    def add(self, obj):
        self.ensure_one()
        self.execution_ids.add(obj, self)

    def _countVariable(self):
        for s in self:
            count = 0
            if s.elemente_ids:
                s.env.cr.execute(
                    "SELECT text from smart_contract_element where contract_id=%s and text IS NOT NULL",
                    (s.id,))
                elem = s.env.cr.fetchall()
                text = "".join([x[0] for x in elem]) if elem else ""
                clean_text = html.unescape(text)
                count = self.env['smart.contract.element']._count_sc_var_spans(clean_text)
            s.variable_count = count

    @api.depends('elemente_ids', 'elemente_ids.text')
    def _compute_variable_status(self):
        for s in self:
            unresolved = 0
            status_map = {}
            for elem in s._iter_all_elements():
                ps = elem._resolve_status()
                if ps['total']:
                    unresolved += int(ps.get('unresolved', 0) or 0)
                    key = elem.name or (_('Element #%s') % elem.id)
                    status_map[key] = ps
            s.variable_unresolved_count = unresolved
            s.variable_status_json = json.dumps(status_map, ensure_ascii=False, default=str)

    def _iter_all_elements(self):
        """Yield every element of this contract, recursing into child_ids."""
        self.ensure_one()

        def _walk(elements):
            for el in elements:
                yield el
                if el.child_ids:
                    yield from _walk(el.child_ids)

        yield from _walk(self.elemente_ids)

    def action_show_unresolved_variables(self):
        self.ensure_one()
        unresolved_ids = [
            elem.id for elem in self._iter_all_elements()
            if elem._resolve_status()['unresolved'] > 0
        ]
        return {
            'type': 'ir.actions.act_window',
            'name': _('Unresolved Variables'),
            'res_model': 'smart.contract.element',
            'view_mode': 'list,form',
            'domain': [('id', 'in', unresolved_ids)],
            'target': 'current',
        }

    def serialRacursiveChildElement(self, setElements):
        return [(0, 0, {
                    "name": a.name,
                    "numar": a.numar,
                    "tip": a.tip,
                    "text": a.text,
                    "child_ids": a.child_ids and self.serialRacursiveChildElement(a.child_ids) or [],
                    "attribute_ids": [(0, 0, {
                            "name": adro.name,
                            "data": adro.data,
                            "number": adro.number,
                            "currency_id": adro.currency_id.id,
                            "text": adro.text,
                        }) for adro in a.attribute_ids]
                }) for a in setElements]

    def serialRacursiveChildContract(self, setElements):
        return [(0, 0, {
                    "company_id": a.company_id.id,
                    "document_type": a.document_type,
                    "elemente_ids": self.serialRacursiveChildElement(a.elemente_ids)
                }) for a in setElements]

    def _can_change_regulation_adition_id(self):
        for s in self:
            s.can_change_regulation_adition_id = True
            if any(child.status != 'draft' for child in s.child_ids):
                s.can_change_regulation_adition_id = False

    @api.onchange("regulation_id")
    def change_regulation_id(self):
        self.signed_date = False

    @api.onchange("template_contract_id")
    def populate_with_data_change(self):
        template = self.template_contract_id
        if not template:
            return
        self.company_id = template.company_id.id
        self.document_type = template.document_type
        # ``type`` and ``regulation_id`` are only copied when the template
        # actually carries them: a template that leaves them empty must not
        # erase what the document already has. Both are required on the
        # contract - the Contract Set is what numbers it - so blanking them
        # left the document unsavable ("Contract Set" empty) after simply
        # picking a template.
        if template.type:
            self.type = template.type
        if template.regulation_id:
            self.regulation_id = template.regulation_id.id


    def populate_with_data(self):
        self.ensure_one()
        if not self.template_contract_id:
            raise UserError("No Template selected")
        if self.template_contract_id.related_object_ids:
            self.sudo().related_object_ids = [(2, i) for i in self.related_object_ids.mapped("id")] + [(0, 0, {
                    "server_action": ro.server_action.id,
                    "autoexec": ro.autoexec,
                    "racursiv": ro.racursiv,
                    "exec_date": ro.exec_date,
                    "aditional_data_ids": [(0, 0, {
                            "name": adro.name,
                            "data": adro.data,
                            "number": adro.number,
                            "currency_id": adro.currency_id.id,
                            "text": adro.text,
                            }) for adro in ro.aditional_data_ids]
                }) for ro in self.template_contract_id.related_object_ids]
        if self.template_contract_id.child_ids:
            self.sudo().child_ids = [(2, i) for i in self.child_ids.mapped("id")] + self.serialRacursiveChildContract(self.template_contract_id.child_ids)
        if self.template_contract_id.elemente_ids:
            root_elements = self.template_contract_id.elemente_ids.filtered(lambda e: not e.parent_id)
            self.sudo().elemente_ids = [(2, i) for i in self.elemente_ids.mapped("id")] + self.serialRacursiveChildElement(root_elements)
        self.sudo().reNumber()
        self.sudo().sync_add_placeholders()

    def sync_add_placeholders(self):
        """Create KV records backing every editable ``add`` placeholder found
        in the contract's element texts (recursively). Safe to call repeatedly."""
        for s in self:
            for elem in s._iter_all_elements():
                elem._sync_add_placeholders()
        return True

    @api.onchange('parent_id')
    def change_partner(self):
        if self.parent_id:
            self.partner_id = self.parent_id.partner_id.id
            self.legal_partner_id = self.parent_id.legal_partner_id.id

    @api.model_create_multi
    def create(self, values):
        for value in values:
            value['is_child'] = False
            parent_id = value.get('parent_id')
            if parent_id:
                parent = self.browse(parent_id)
                if not value.get('partner_id') and parent.partner_id:
                    value['partner_id'] = parent.partner_id.id
                if not value.get('legal_partner_id') and parent.legal_partner_id:
                    value['legal_partner_id'] = parent.legal_partner_id.id
        res = super(Contract, self).create(values)
        return res

    def default_get(self, lista):
        res = super(Contract,self).default_get(lista)
        res['partner_id'] = self.env.context.get('partner_id')

        if self.env.context.get('contract_type') == 'sale':
            res['contract_type'] = 'sale'
            res['type'] = 'custommer'
            
        if self.env.context.get('contract_type')  == 'purchase':
            res['contract_type'] = 'purchase'
            res['type'] = 'supplier'
        return res

    def intocmire(self):
        if self.parent_id and self.parent_id.nr_document == False:
            raise UserError("Please set a number for parent contract first!")
        self.status = 'intocmit'
        self.data_intocmirii = datetime.now().date().strftime('%Y-%m-%d')


    @api.depends('create_date', 'data_intocmirii', 'document_type', 'nr_document')
    def set_name(self):
        for s in self:
            if s.data_intocmirii:
                date = s.data_intocmirii.strftime("%Y-%m-%d")
            elif s.create_date:
                date = s.create_date.strftime("%Y-%m-%d")
            else:
                date = datetime.now().date().strftime("%Y-%m-%d")
            
            if s.document_type == 'contract':
                if s.nr_document:
                    s.name = _("Contract %s from %s") % (s.nr_document, date)
                else:
                    s.name = _("Draft Contract from %s") % date
                    
            elif s.document_type == 'act':
                if s.nr_document:
                    parent_nr = s.parent_id.nr_document if s.parent_id else ''
                    s.name = _("Contract Addendum %s for %s from %s") % (s.nr_document, parent_nr, date)
                else:
                    s.name = _("Draft Contract Addendum from %s") % date
                
    def _check_sign_rights(self):
        """Cine are voie să semneze contractul.

        Semnarea nu e o editare oarecare. Pe un contract de ACHIZIȚIE ea
        execută acțiuni de achiziție: `purchase_contract` creează contractele
        de facturare și confirmă comanda
        (`purchase_contract/models/smart_contract.py`). Fără poarta asta,
        `set_signed` era o cale prin care oricine cu drept de scriere pe
        `smart.contract` ajungea să confirme comenzi de achiziție - fără să
        aibă niciun drept de achiziție. Escaladare de privilegii, nu doar
        semnătură nelegitimă.

        Deocamdată e gardată doar achiziția: pe vânzare semnătura urmează alt
        flux, iar restrângerea ei fără să știm cine semnează acolo ar rupe
        procesul existent. Când se decide, se adaugă aici ramura, în același
        loc.
        """
        semnatar = 'smart_contract.group_smart_contract_signer'
        for contract in self:
            if contract.contract_type != 'purchase':
                continue
            if not self.env.user.has_group(semnatar):
                raise UserError(_(
                    "Nu aveți dreptul să semnați contractul de achiziție "
                    "„%(contract)s”. Semnarea creează contractele de facturare "
                    "și confirmă comanda, deci o face un manager de achiziții "
                    "(grupul „Semnatar Contracte”).",
                    contract=contract.display_name))

    def set_signed(self):
        if not self.signed_date:
            raise UserError("Signed date is not set!")
        self._check_sign_rights()
        self.status = 'semnat'
        if not self.nr_document:
            self.setNumber()

    def set_recive(self):
        self.status = 'receptionat'

    def cancel(self):
        self.status = 'anulat'
        self.sale_ids.action_cancel()

    @api.depends("sale_ids", "valoare_fixa", "purchase_ids")
    def _computeValues(self):
        def computeCurrency(put, out, value, obj, company=None, date=None):
            if not date:
                date = fields.Datetime.now()
            if not company:
                company = obj.company_id
            return put.with_company(company)._convert(value, out, company, date)

        def getTax(obj, company=None):
            if not company:
                company = self.env.company
            IrDefault = obj.env['ir.default'].with_company(company)
            return obj.env['account.tax'].with_company(company).browse(IrDefault._get('product.template', 'taxes_id', company_id=company))


        for s in self:
            company = s.company_id or self.env.company
            # Agregatele de valoare se calculeaza din documentele legate INDIFERENT de
            # drepturile cititorului: un achizitor care semneaza un contract de
            # achizitie nu are de ce sa aiba drept pe sale.order, si invers. Fara sudo,
            # simpla recalculare ridica AccessError, fiindca ORM-ul interogheaza
            # sale.order chiar si cand relatia e goala. Vizibilitatea documentelor in
            # interfata rimine tratata separat, prin taburi.
            s = s.sudo()
            if s.sale_ids and s.valoare_fixa==0:
                am = [(
                        computeCurrency(i.currency_id, s.currency_id, i.amount_total, i, company=company, date=i.date_order),
                        computeCurrency(i.currency_id, s.currency_id, i.amount_untaxed, i,  company=company, date=i.date_order),
                        computeCurrency(i.currency_id, s.currency_id, i.amount_tax, i, company=company, date=i.date_order)
                        ) for i in s.sale_ids.filtered(lambda r: r.company_id == company)]
                valoare = sum(map(lambda x:x[0], am))
                valoare_no_vat = sum(map(lambda x:x[1],am))
                s.valoare = valoare if valoare!=s.valoare else s.valoare
                s.valoare_fara_tva = valoare_no_vat if valoare_no_vat!=s.valoare_fara_tva else s.valoare_fara_tva
                s.val_triger = s.valoare
            elif s.purchase_ids:
                am = [(
                    computeCurrency(i.currency_id, s.currency_id, i.amount_total, i, company=i.company_id,
                                    date=i.date_order),
                    computeCurrency(i.currency_id, s.currency_id, i.amount_untaxed, i, company=i.company_id,
                                    date=i.date_order),
                    computeCurrency(i.currency_id, s.currency_id, i.amount_tax, i, company=i.company_id,
                                    date=i.date_order)
                ) for i in s.purchase_ids]
                valoare = sum(map(lambda x: x[0], am))
                valoare_no_vat = sum(map(lambda x: x[1], am))
                s.valoare = valoare if valoare != s.valoare else s.valoare
                s.valoare_fara_tva = valoare_no_vat if valoare_no_vat != s.valoare_fara_tva else s.valoare_fara_tva
                s.val_triger = s.valoare
            else:
                tax = getTax(s)._filter_taxes_by_company(company).compute_all(s.valoare_fixa)
                s.valoare = tax["total_included"]
                s.valoare_fara_tva = tax["total_excluded"]
                s.val_triger = s.valoare


    #========================  Controls

    def setNumber(self):
        self.ensure_one()
        if self.document_type == 'contract':
            self.nr_document = self.regulation_id.getNext()
        elif self.document_type == 'act':
            if not self.parent_id.regulation_adition_id:
                # Toate actele contractului, și cele pe care semnatarul nu le vede.
                self.nr_document = len(self.parent_id.sudo().child_ids.filtered(lambda x:x.status not in ['draft','anulat']))
            else:
                self.nr_document = self.parent_id.regulation_adition_id.getNext()
        self.set_name()

        # Confirmarea ofertelor la numerotare priveste doar contractele care AU
        # oferte de vanzare. Pe un contract de achizitie citirea `sale_ids` ar cere
        # semnatarului drept pe sale.order degeaba — ORM-ul interogheaza sale.order
        # chiar si cand relatia e goala, deci simpla citire ridica AccessError.
        if self.contract_type != 'purchase' and self.sale_ids:
            for s in self.sale_ids.filtered(lambda x: x.state in ['draft','sent']):
                s.action_confirm()
        return True


    def ParseVariable(self):
        for s in self:
            s.elemente_ids.parseAll()


    def reNumber(self):
        return self.elemente_ids.reNumber()


    def web_edit(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'name': "Results of the Survey",
            'target': 'self',
            'url': "/smart_contract/%(request_id)s" % {'request_id': self.id}
        }



    def write(self, values):
        res = super(Contract, self).write(values)
        if values.get("elemente_ids", None):
            self.updateContractElem(self.elemente_ids, self.id)
        return res


    def updateContractElem(self, o, cid):
        for i in o:
            i.contract_id = cid
            if i.child_ids:
                self.updateContractElem(i.child_ids, cid)


    def postMail(self, *args, **kwargs):
        if kwargs.get('error'):
            kwargs['body'] = tools.ustr(kwargs.get('error'))
        for s in self:
            partner = [self.create_uid.partner_id.id, self.write_uid.partner_id.id]
            kwargs['partner_ids'] = partner
            kwargs['subtype'] = 'email'
            s.message_post(**kwargs)



    def _get_report_base_filename(self):
        self.ensure_one()
        name = None
        if self.document_type == 'contract' and not self.nr_document:
            name = _('Contract %s') % (self.name,)
        elif self.document_type == 'act' and not self.nr_document:
            name = _('Contract Addendum %s la Contract %s') % (self.name, self.parent_id.nr_document)
        elif self.document_type == 'contract' and self.nr_document:
            name = _('Contract %s') % (self.nr_document,)
        elif self.document_type == 'act' and self.nr_document:
            name = _('Contract Addendum %s for %s') % (self.nr_document, self.parent_id.nr_document)
        else:
            name = "Contract " + self.name
        return name

    show_regulation = fields.Boolean(string="Show Regulation Serie", compute="_regulation_show")


    def _compute_show_regulation(self):
        res = False
        if not self.nr_document and self.document_type == 'contract':
            res = True
        return res

    @api.depends('nr_document', 'document_type')
    def _regulation_show(self):
        # Compute methods can receive a recordset of any size (e.g. when
        # several contracts/annexes are read together). Iterate so the
        # per-record helper (_compute_show_regulation, which add-on modules
        # override and which reads singleton fields) is always called on one
        # record at a time.
        for rec in self:
            rec.show_regulation = rec._compute_show_regulation()

    required_regulation = fields.Boolean(string="Require regulation", compute="_get_regulation_required")


    def _get_regulation_required_compute(self):
        res = False
        if self.document_type=='contract':
            res = True
        return res

    @api.depends('document_type')
    def _get_regulation_required(self):
        # Same reason as _regulation_show: iterate over the recordset so the
        # singleton helper runs once per record.
        for rec in self:
            rec.required_regulation = rec._get_regulation_required_compute()

    # ------------------------------------------------------------------
    #  Generated PDF (report attachment)
    # ------------------------------------------------------------------
    #  Every flow that mails or attaches the contract PDF goes through the
    #  helpers below, so a contract is never shipped with an outdated copy: a
    #  stored PDF is reused only while nothing the report renders has changed
    #  since it was produced, and re-rendered otherwise. Without this, sending
    #  a contract twice reused the PDF built for the first send and edits made
    #  in between (article texts, annexes, product tables) never reached the
    #  recipient.
    REPORT_REF = "smart_contract.smart_contract_pdf_report"

    def _report_attachment_name(self):
        """File name under which the generated contract PDF is stored."""
        self.ensure_one()
        if not self.name:
            # ``name`` is filled in by set_name() as a side effect of computing
            # ``nr_document``, which may still be pending on a contract created
            # in this very request. Without this, the PDF would be stored under a
            # placeholder name and never recognised as the contract's PDF again.
            self.set_name()
        return '%s.pdf' % (self.name or _('Contract'),)

    def _report_content_records(self):
        """Records whose data is rendered inside this contract's PDF.

        Returned as a *list of recordsets* because several models are involved.
        Used by :meth:`_report_content_last_update` to tell whether an already
        generated PDF still matches the document. Modules that add content to
        the report extend this list (``smart_contract_annex`` adds the annexes
        bundled into the same PDF).
        """
        self.ensure_one()
        elements = self.env['smart.contract.element'].browse(
            [elem.id for elem in self._iter_all_elements()])
        return [self, elements, elements.attribute_ids, self.related_data_ids]

    def _report_content_last_update(self):
        """Latest write date over everything the contract PDF renders."""
        self.ensure_one()
        stamps = [
            record.write_date
            for records in self._report_content_records()
            for record in records
        ]
        return max((stamp for stamp in stamps if stamp), default=None)

    @staticmethod
    def _attachment_generated_after(attachment, last_update):
        """Return ``True`` when ``attachment`` was produced after ``last_update``.

        All writes of a single transaction share the same timestamp, so a PDF
        rendered right after an edit counts as produced after it.
        """
        generated_at = attachment and (attachment.write_date or attachment.create_date)
        if not generated_at:
            return False
        return not last_update or generated_at >= last_update

    def _is_report_attachment_current(self, attachment):
        """Return ``True`` when ``attachment`` was generated after the last
        change made to the contract, i.e. it still matches the document."""
        self.ensure_one()
        return self._attachment_generated_after(
            attachment, self._report_content_last_update())

    def _find_report_attachments(self, res_model=None, res_id=None):
        """Stored PDFs of this contract on the given record, newest first.

        Defaults to the copies stored on the contract itself.
        """
        self.ensure_one()
        return self.env['ir.attachment'].search([
            ('res_model', '=', res_model or self._name),
            ('res_id', '=', res_id or self.id),
            ('name', '=', self._report_attachment_name()),
        ], order='id desc')

    def _find_current_report_attachment(self, res_model=None, res_id=None):
        """Stored PDF that still matches the contract, empty recordset when the
        contract changed since the last one was generated."""
        self.ensure_one()
        last_update = self._report_content_last_update()
        for attachment in self._find_report_attachments(res_model, res_id):
            if self._attachment_generated_after(attachment, last_update):
                return attachment
        return self.env['ir.attachment']

    def _render_report_pdf(self):
        """Render the contract PDF and return its raw bytes."""
        self.ensure_one()
        return self.env['ir.actions.report']._render_qweb_pdf(
            self.REPORT_REF, self.id)[0]

    def _build_report_attachment(self, res_model=None, res_id=None):
        """Render the contract PDF and store it as a new attachment."""
        self.ensure_one()
        return self.env['ir.attachment'].create({
            'name': self._report_attachment_name(),
            'type': 'binary',
            'datas': base64.b64encode(self._render_report_pdf()),
            'res_model': res_model or self._name,
            'res_id': res_id or self.id,
            'mimetype': 'application/pdf',
        })

    def _get_report_attachment(self):
        """Return an up-to-date PDF of this contract, stored on the contract.

        Re-renders it whenever the contract changed after the last stored copy
        was produced, so re-sending a contract always ships its current
        content. Outdated copies are kept: they may already be attached to
        messages sent earlier, which must keep showing what was actually sent.
        """
        self.ensure_one()
        return self._find_current_report_attachment() or self._build_report_attachment()

    def _attach_report_to_record(self, record):
        """Store an up-to-date contract PDF on ``record`` (a sale/purchase
        order) and return that attachment.

        A copy already attached under the same name is refreshed in place
        rather than duplicated, so the order never keeps an outdated contract
        PDF next to the current one.
        """
        self.ensure_one()
        existing = self._find_report_attachments(record._name, record.id)[:1]
        if existing and self._is_report_attachment_current(existing):
            return existing
        if existing:
            existing.write({'datas': base64.b64encode(self._render_report_pdf())})
            return existing
        return self._build_report_attachment(record._name, record.id)

    def action_add_attachment(self):
        """Attach the (re)generated contract PDF to the sale orders it covers."""
        for contract in self:
            for sale in contract.sale_ids:
                contract._attach_report_to_record(sale)
        return True


class ContractElement(models.Model):
    """Declarative sc-var parser for contract element templates.

    PARSER FORMAT & USAGE:
    =====================
    Contract elements embed variables in HTML using <span class="sc-var"> tags
    with metadata in data-* attributes. This replaces the old ${variable} syntax.

    Example HTML:
        <p>Tenant: <span class="sc-var sc-var--pull" data-sens="pull"
           data-name="contract.partner_id.name" data-type="text">[Name]</span></p>

    Data attributes:
      - data-sens: "pull" (read value) or "add" (create editable placeholder)
      - data-name: Variable path (see Namespaces below)
      - data-type: Type hint—text, integer, float, monetary, datetime, date

    NAMESPACES:
    ===========
    Three namespaces are available in variable paths:

    1. contract.*
       - Direct field access on the smart.contract record
       - Example: contract.partner_id.name, contract.date_start
       - Methods supported: contract.method() if whitelisted in
         smart_contract.parser.method_allowlist config param

    2. attrelation.*
       - Key-value metadata linked to the contract (not element)
       - Created by admin or auto-synced from "add" placeholders
       - Example: attrelation.index_base, attrelation.parking_spots
       - Data type determines storage: text, float, currency, datetime

    3. localrelation.*
       - Key-value metadata linked to this element only
       - Auto-synced from "add" placeholders in the element's text
       - Example: localrelation.tenant_signature
       - Scoped to the element; not visible in other elements

    PARSING FLOW:
    =============
    _parse() reads every sc-var span, resolves the path, and returns mutated
    HTML with:
      - Resolved spans: class="sc-var sc-var--resolved", text replaced with
        formatted value, data-* attributes stripped
      - Unresolved spans: class="sc-var sc-var--unresolved", text unchanged,
        data-* attributes kept (for debugging/UI feedback)

    _resolve_status() is a read-only dry-run that counts resolved/unresolved
    spans without modifying the element. Used by _compute_variable_status()
    to feed contract-level reporting (variable_unresolved_count, etc.).

    SECURITY:
    =========
    Path resolution enforces whitelist checks:
      - Max traversal depth: smart_contract.parser.max_depth (default 10)
      - Field blocklist: smart_contract.parser.field_blocklist (CSV, default: env, _cr, _uid)
      - Method allowlist: smart_contract.parser.method_allowlist (CSV, default: empty)

    Add sense ("add") is forbidden on contract fields to prevent unintended
    writes. Only attrelation/localrelation support "add".

    HTML ATTRIBUTES:
    ================
    The text field uses sanitize_attributes=False to preserve data-* metadata
    through Odoo's HTML sanitizer. This is safe because contract content is
    authored only by internal (trusted) users.

    MIGRATION FROM ${} SYNTAX:
    ==========================
    Old: <p>${contract.partner_id.name}</p>
    New: <p><span class="sc-var sc-var--pull" data-sens="pull"
         data-name="contract.partner_id.name" data-type="text">[Name]</span></p>

    Benefits of the new format:
      - Type hints enable correct data formatting (dates, currency)
      - Metadata survives HTML round-trips (sanitization, export, re-import)
      - UI can style resolved vs. unresolved spans differently
      - Admin can create "add" placeholders that appear as editable fields
    """

    _name = "smart.contract.element"
    _description = "Smart Contract element"
    _order = "order ASC"

    name = fields.Char(string="Name")
    numar = fields.Char(string="Number")
    tip = fields.Selection([("capitol", "Chapter"), ("articol", "Article"), ("alineat","Paragraph")], string="Type")
    # sanitize_attributes=False keeps the data-sens/data-name/data-type markers
    # of sc-var spans; the default Html sanitizer strips unknown data-* attrs,
    # which would make the declarative parser unable to see its own metadata.
    text = fields.Html(string="Content", sanitize_attributes=False)
    cleartext = fields.Html(string="Content", compute="_reportClearText")
    child_ids = fields.One2many(comodel_name="smart.contract.element",
                                inverse_name="parent_id", string="Childs")
    parent_id = fields.Many2one(comodel_name="smart.contract.element", string="Parent", ondelete="cascade")
    contract_rel_id = fields.Many2one(comodel_name="smart.contract", string="Contract", ondelete="restrict")
    contract_id = fields.Many2one(comodel_name="smart.contract", string="Contract", ondelete="cascade")
    attribute_ids = fields.One2many("smart.contract.related.data", "element_id", "Element Attributes")
    order = fields.Integer(string='Order')


    # ------------------------------------------------------------------
    #  Declarative variable parser (sc-var spans)
    # ------------------------------------------------------------------
    @staticmethod
    def _is_sc_var_span(span):
        return 'sc-var' in (span.get('class') or '').split()

    @api.model
    def _count_sc_var_spans(self, text):
        """Count ``sc-var`` spans inside an HTML string (cheap regex scan)."""
        if not text:
            return 0
        # Match opening <span ...> tags whose class attribute mentions sc-var.
        return len(re.findall(
            r'<span\b[^>]*\bclass\s*=\s*"[^"]*\bsc-var\b[^"]*"', text, flags=re.IGNORECASE))

    def _reportClearText(self):
        for s in self:
            text = s.text
            if text:
                try:
                    tree = lxml_html.fragment_fromstring(text, create_parent='div')
                    for span in tree.iter('span'):
                        if not s._is_sc_var_span(span):
                            continue
                        inner = span.text_content() or ''
                        span.text = re.sub(r'.', '_', inner) if inner else '____'
                        for child in list(span):
                            span.remove(child)
                    text = s._serialize_inner(tree)
                except Exception:
                    # Fallback: leave content untouched on malformed HTML.
                    _logger.warning("Could not clear-text element %s", s.id, exc_info=True)
            s.cleartext = text

    def parseAll(self):
        for s in self:
            s.parseRacursive()

    def parseRacursive(self):
        if self.text:
            self.text = self._parse()
        if self.child_ids:
            for s in self.child_ids:
                s.parseRacursive()

    # -- system-parameter helpers --------------------------------------
    def _parser_param(self, key, default):
        return self.env['ir.config_parameter'].sudo().get_param(
            'smart_contract.parser.%s' % key, default)

    # -- resolver ------------------------------------------------------
    def _resolve_var(self, sens, name, vtype):
        head = name.split('.', 1)[0]
        if head == 'contract':
            if sens == 'add':
                raise ParsePathError("'add' cannot write in the contract field: %s" % name)
            return self._resolve_contract(name)
        if head in ('attrelation', 'localrelation'):
            return self._resolve_kv(sens, head, name, vtype)
        raise ParsePathError("Namespace necunoscut: %s" % name)

    def _resolve_contract(self, name):
        parts = name.split('.')[1:]
        max_depth = int(self._parser_param('max_depth', '10') or 10)
        if len(parts) > max_depth:
            raise ParsePathError("Adancime depasita: %s" % name)
        blocklist = {f.strip() for f in self._parser_param('field_blocklist', '').split(',') if f.strip()}
        obj = self.contract_id
        for i, part in enumerate(parts):
            is_last = (i == len(parts) - 1)
            if part.endswith('()'):
                if not is_last:
                    raise ParsePathError("Method call only at the end: %s" % name)
                return self._call_method(obj, part[:-2], name)
            if not isinstance(obj, models.BaseModel):
                raise ParsePathError("Cannot traverse non-recordset: %s" % name)
            if part not in obj._fields or part in blocklist:
                raise ParsePathError("Forbidden field '%s' in %s" % (part, name))
            obj = obj[part]
            if is_last:
                return obj
        return obj

    def _call_method(self, obj, meth, name):
        allow = {m.strip() for m in self._parser_param('method_allowlist', '').split(',') if m.strip()}
        if meth not in allow:
            raise ParsePathError(
                "Forbidden method '%s' (add to smart_contract.parser.method_allowlist)" % meth)
        func = getattr(obj, meth, None)
        if not callable(func):
            raise ParsePathError("Not a callable method: %s" % name)
        return func()

    _TYPE_FIELD = {'text': 'text', 'integer': 'number_int', 'float': 'number_float',
                   'monetary': 'number', 'datetime': 'data', 'date': 'data_date'}

    def _resolve_kv(self, sens, scope, name, vtype):
        parts = name.split('.')
        if len(parts) < 2:
            raise ParsePathError("Cheie lipsa: %s" % name)
        key = parts[1]
        rs = self.contract_id.related_data_ids if scope == 'attrelation' else self.attribute_ids
        rec = rs.getData(key)
        if not rec:
            return None
        return getattr(rec, self._TYPE_FIELD.get(vtype, 'text'), None)

    # -- value formatting ----------------------------------------------
    def _format_value(self, value, vtype):
        if value is None or value is False:
            return ''
        lang = self.env['res.lang'].search([('code', '=', self.env.user.lang)], limit=1)
        if not lang:
            lang = self.env['res.lang'].search([('code', '=', 'en_US')], limit=1)
        try:
            if isinstance(value, models.BaseModel):
                return value.display_name or ''
            if isinstance(value, datetime):
                fmt = (lang.date_format if lang else None) or '%Y-%m-%d'
                return value.strftime(fmt)
            if isinstance(value, date):
                fmt = (lang.date_format if lang else None) or '%Y-%m-%d'
                return value.strftime(fmt)
            if isinstance(value, bool):
                return _('True') if value else _('False')
            if isinstance(value, float):
                try:
                    return lang.format('%.2f', value) if lang else '%.2f' % value
                except Exception:
                    return '%.2f' % value
            if isinstance(value, int):
                return str(value)
        except Exception:
            _logger.warning("Could not format value %r as %s", value, vtype, exc_info=True)
        return tools.ustr(value)

    # -- HTML helpers --------------------------------------------------
    @staticmethod
    def _serialize_inner(tree):
        """Serialize the *inner* html of a wrapper element (drop the wrapper)."""
        parts = []
        if tree.text:
            parts.append(tree.text)
        for child in tree:
            parts.append(lxml_html.tostring(child, encoding='unicode'))
        return ''.join(parts)

    # -- main parse ----------------------------------------------------
    def _resolve_span_value(self, span):
        """Resolve a single sc-var span.

        Returns a ``(status, payload)`` tuple: ``('resolved', value)`` or
        ``('unresolved', reason)``. No mutation; shared by the renderer
        (:meth:`_parse`) and the read-only status probe (:meth:`_resolve_status`)."""
        sens = span.get('data-sens') or 'pull'
        name = span.get('data-name') or ''
        vtype = span.get('data-type') or 'text'
        try:
            value = self._resolve_var(sens, name, vtype)
            if value is None:
                raise ParsePathError(_("Missing value: %s") % name)
        except ParsePathError as e:
            return ('unresolved', tools.ustr(e))
        return ('resolved', value)

    def _parse(self):
        """Resolve every ``sc-var`` span in ``self.text`` and return the new
        inner HTML, mutating each span to its resolved/unresolved state."""
        self.ensure_one()
        text = self.text or ''
        if not text:
            return text
        text = html.unescape(text)
        tree = lxml_html.fragment_fromstring(text, create_parent='div')
        self.action_sync_add_placeholders()
        for span in tree.iter('span'):
            if not self._is_sc_var_span(span):
                continue
            sens = span.get('data-sens') or 'pull'
            # Reset to the initial colored state for this sens.
            base_cls = 'sc-var sc-var--add' if sens == 'add' else 'sc-var sc-var--pull'
            span.set('class', base_cls)
            status, value = self._resolve_span_value(span)
            if status == 'unresolved':
                span.set('class', 'sc-var sc-var--unresolved')
                continue
            # Success: write the value, mark resolved and strip data-* markers.
            for child in list(span):
                span.remove(child)
            span.text = self._format_value(value, span.get('data-type') or 'text')
            span.set('class', 'sc-var sc-var--resolved')
            for attr in ('data-sens', 'data-name', 'data-type'):
                if attr in span.attrib:
                    del span.attrib[attr]
        return self._serialize_inner(tree)

    def _resolve_status(self):
        """Read-only dry-run: count resolved/unresolved sc-var spans without
        mutating ``self.text``. Replaces the old per-record ``_parse_status``
        attribute (Odoo records cannot hold arbitrary attributes)."""
        self.ensure_one()
        resolved = 0
        unresolved = 0
        unresolved_vars = []
        text = self.text or ''
        if text:
            text = html.unescape(text)
            tree = lxml_html.fragment_fromstring(text, create_parent='div')
            for span in tree.iter('span'):
                if not self._is_sc_var_span(span):
                    continue
                status, payload = self._resolve_span_value(span)
                if status == 'unresolved':
                    unresolved += 1
                    unresolved_vars.append({'name': span.get('data-name') or '', 'reason': payload})
                else:
                    resolved += 1
        return {
            'resolved': resolved,
            'unresolved': unresolved,
            'unresolved_vars': unresolved_vars,
            'total': resolved + unresolved,
        }

    # -- add-placeholder synchronisation -------------------------------
    def _sync_add_placeholders(self):
        """Create the KV records backing every ``data-sens="add"`` span found
        in this element's text. Does not duplicate existing keys."""
        self.ensure_one()
        if not self.text:
            return
        try:
            text = html.unescape(self.text)
            tree = lxml_html.fragment_fromstring(text, create_parent='div')
        except Exception:
            _logger.warning("Could not parse element %s for add placeholders", self.id, exc_info=True)
            return
        DataSet = self.env['smart.contract.related.data']
        kv_type_map = {'text': 'text', 'integer': 'float', 'float': 'float',
                       'monetary': 'currency', 'currency': 'currency' ,'datetime': 'datetime', 'date': 'datetime'}
        for span in tree.iter('span'):
            if not self._is_sc_var_span(span):
                continue
            if (span.get('data-sens') or '') != 'add':
                continue
            name = span.get('data-name') or ''
            vtype = span.get('data-type') or 'text'
            value = span.get('data-value') or ''
            parts = name.split('.')
            if len(parts) < 2:
                continue
            scope, key = parts[0], parts[1]
            kv_type = kv_type_map.get(vtype, 'text')

            if kv_type == 'float':
                    val_field = 'number_float'
            elif kv_type == 'currency':
                    val_field = 'currency_id'
            elif kv_type == 'datetime':
                    val_field = 'data'
            else:
                    val_field = 'text'

            if scope == 'attrelation':
                existing = self.contract_id.related_data_ids.filtered(lambda r: r.name == key)
                if existing:
                    existing.write({val_field: value, 'type': kv_type})
                                                                   
                else:
                    DataSet.create({
                        'name': key,
                        'type': kv_type,
                        'contract_id': self.contract_id.id,
                         val_field: value,
                        'element_id': self.id,
                    })

            elif scope == 'localrelation':
                existing = self.attribute_ids.filtered(lambda r: r.name == key)
                if existing:
                    existing.write({'type': kv_type})
                DataSet.create({
                    'name': key,
                    'type': kv_type,
                    'element_id': self.id,
                })

    def action_sync_add_placeholders(self):
        for s in self:
            s._sync_add_placeholders()
        return True


    def CapCr(self):
        for i in range(1000):
            rmn = ToRoman(i+1).roman
            yield _("Cap.%s") % (rmn,)

    def ArtCr(self):
        for i in range(1000):
            yield _("Art.%s") % (i+1,)

    def AlinCr(self):
        for i in range(ord('a'), ord('z')+1):
            yield _("Alin.%s") % chr(i)


    def reNumber(self, art=None):
        x = 1
        cap = self.CapCr()
        art = art or self.ArtCr()
        alin = self.AlinCr()
        def getNext(tip):
            if tip == 'capitol':
                return next(cap)
            elif tip == 'articol':
                return next(art)
            elif tip == 'alineat':
                return next(alin)

        for s in self:
            s.order = x
            s.numar = getNext(s.tip)
            x += 1
            if s.child_ids:
                s.child_ids.reNumber(art=art)


    def write(self, values):
        if values.get('child_ids', None):
            i = 0
            new_child_ids = []
            for cmd in values.get('child_ids'):
                if cmd[0] == 0:
                    i += 1
                    if len(cmd) >= 3 and isinstance(cmd[2], dict):
                        cmd[2]["order"] = i
                    new_child_ids.append(cmd)
                elif cmd[0] == 1: 
                    i += 1
                    if len(cmd) >= 3 and isinstance(cmd[2], dict):
                        cmd[2]["order"] = i
                    else:
                        new_child_ids.append((1, cmd[1], {"order": i}))
                        continue
                    new_child_ids.append(cmd)
                elif cmd[0] == 4:
                    i += 1
                    new_child_ids.append((1, cmd[1], {"order": i}))
                elif cmd[0] in (2, 3, 5, 6):  
                    new_child_ids.append(cmd)
            values['child_ids'] = new_child_ids
        res = super(ContractElement, self).write(values)
        return res

    def default_get(self, fields=["tip", "parent_id", "contract_id"]):
        res = super(ContractElement, self).default_get(fields)
        setlist = ['contract', 'capitol', 'articol', 'alineat']
        if self.env.context.get('type', None):
            nextItem = setlist.index(self.env.context.get('type', None))
            res["tip"] = len(setlist)==nextItem+1 and setlist[-1] or setlist[nextItem+1]
        if self.env.context.get("element", None):
            res["parent_id"] = self.env.context.get("element")
        return res

    @api.model_create_multi
    def create(self, values):
        for value in values:
            if 'order' not in value:
                tip = value.get('tip')
                if value.get('parent_id', None):
                    parent_id = value.get('parent_id')
                    parent = self.browse(parent_id)
                    if not parent.child_ids:
                        value['order'] = 1
                    else:
                        value['order'] = len(parent.child_ids) + 1
                else:
                    x = self.search([('tip', '=', tip)])
                    if not x:
                        value['order'] = 1
                    else:
                        value['order'] = len(x) + 1
        res = super(ContractElement, self).create(values)
        # ``create`` is @api.model_create_multi, so ``res`` may hold several
        # elements belonging to different contracts (e.g. saving a contract
        # with several annexes batches all their element creates together).
        # Resolve ``contract_id`` per record - a plain ``res.contract_rel_id.id``
        # would raise "Expected singleton" as soon as the batch spans more than
        # one contract.
        contracts = self.env['smart.contract']
        for element in res:
            if element.parent_id:
                element.contract_id = element.parent_id.contract_id.id
            elif element.contract_rel_id:
                element.contract_id = element.contract_rel_id.id
            contracts |= element.contract_id
        # Renumber each affected contract on its own: ``smart.contract.reNumber``
        # flattens ``elemente_ids``, so a single multi-contract call would mix
        # the numbering across contracts.
        for contract in contracts:
            contract.reNumber()
        return res


class RegulatorNumere(models.Model):
    _name = "smart.contract.regulation"
    _inherit = ["dakai.sequence.code.mixin"]
    _description = "Contract regulation numbers and series"

    # --- configurare mixin: secventa se creeaza automat, prefix editabil ---
    _sequence_field = "serial_id"
    _sequence_prefix_field = "sequence_prefix"
    _sequence_padding = 5

    name = fields.Char(string="Set name")
    # Prefixul din care se construieste automat secventa (ex. "CTR2026" -> "CTR2026-").
    sequence_prefix = fields.Char(
        string="Sequence Prefix",
        help="The prefix used for automatic sequence creation (e.g. CTR2026)."
             "When modified, the linked sequence prefix is automatically updated.")
    # Nu mai e required: daca lipseste, se creeaza automat (mixin). Poate fi
    # inca setat manual catre o secventa existenta.
    serial_id = fields.Many2one("ir.sequence", string="Serial Sequence", copy=False)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company, required=True)
    sequence_current = fields.Char(string="Current Sequence")
    document_type = fields.Selection(selection=[("contract", "Contract"),
                                                ("act", "Contract Addendum")],
                                     string="Document type", default="contract")

    def _sequence_name(self):
        self.ensure_one()
        return "%s - %s" % (self.name or _("Contract Set"),
                            dict(self._fields["document_type"].selection).get(
                                self.document_type, self.document_type or ""))

    def getNext(self):
        self.ensure_one()
        # get-or-create: secventa se creeaza automat daca lipseste (nu mai aruncam eroare)
        number = self._next_code()
        self.sequence_current = number
        return number