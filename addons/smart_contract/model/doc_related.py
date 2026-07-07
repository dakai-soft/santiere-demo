from odoo import api, models, fields, _
from odoo.exceptions import UserError
from datetime import datetime
import logging

_logger = logging.getLogger(__name__)


class DocRelated(models.Model):
    
    _name = "smart.contract.related"
    _description = "Smart Contract Related Codocuments"

    
    res_model = fields.Many2one("ir.model", "Model Data")
    res_id = fields.Integer("Model ID")
    object_id = fields.Reference(selection="_getSourceReference", string="Source Document", store=True)
    contract_id = fields.Many2one("smart.contract", string="Contract")
    contract_origin_id = fields.Many2one("smart.contract", string="Contract Origin", compute="_compute_contract_origin_id")
    name = fields.Many2one("smart.contract.element", string="Contract Element")
    server_action = fields.Many2one("ir.actions.server", string="Server Action", required=True)
    autoexec = fields.Boolean(string="Automatic Execution")
    racursiv = fields.Boolean(string="Racursive Execution")
    racursiv_every = fields.Integer(string="Interval Racursive")
    racursiv_every_type = fields.Selection([('day','Day'), ('month', 'Month'), ('year', 'Year')], string="Recursive Interval Type", default='day')
    exec_date = fields.Datetime("Execution Date")
    aditional_data_ids = fields.One2many("smart.contract.related.data", "related_id", string="Data Set")
    
    def _resolve_default_contract_id(self):
        """Recuperează contractul-părinte din context, astfel încât liniile
        adăugate în one2many-ul de pe contract să păstreze legătura `contract_id`.
        Înainte, contract_id se baza exclusiv pe mecanismul de invers al
        one2many, care nu îl reținea în acest flux (de aceea exista workaround-ul
        `contract_origin_id`, calculat din context)."""
        contract_id = self.env.context.get('default_contract_id')
        if not contract_id and self.env.context.get('active_model') == 'smart.contract':
            contract_id = self.env.context.get('active_id')
        return contract_id

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if 'contract_id' in fields_list and not res.get('contract_id'):
            contract_id = self._resolve_default_contract_id()
            if contract_id:
                res['contract_id'] = contract_id
        return res

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('contract_id'):
                contract_id = self._resolve_default_contract_id()
                if contract_id:
                    vals['contract_id'] = contract_id
        return super().create(vals_list)

    def _compute_contract_origin_id(self):
        for s in self:
            contract = None
            if s.contract_id:
                contract = s.contract_id
            elif s.env.context.get("default_contract_id"):
                contract = s.env.context.get("default_contract_id")
            elif s.env.context.get("default_contract_id"):
                contract = s.env.context.get("default_contract_id")
            s.contract_origin_id = contract

    def name_get(self):
        res = []
        for s in self:
            dname = None
            dname = s.name or s.object_id and s.object_id.name
            dname = dname or "New Cron Exec"
            res.append((s.id, dname))
        return res

    def _getSourceReference(self):
        return [(i.model, i.name) for i in self.env["ir.model"].sudo().search([])]

    def _getSource(self, model):
        self.env.cr.execute("SELECT res_id from smart_contract_related where res_model=%s", (model.id,))
        used_model_ids = [i[0] for i in self.env.cr.fetchall()]
        return self.env[model.model].search([('id','not in',used_model_ids)]).ids

    
    def getDatas(self, keys=[], domain=[]):
        return self.mapped('aditional_data_ids').getDatas(keys=keys, domain=domain)
    
    
    def getData(self, key, domain=[]):
        return self.mapped('aditional_data_ids').getData(key=key, domain=domain)
    
    @api.onchange("server_action")
    
    def setModel(self):
        res = {}
        if self.server_action:
            model = self.server_action.model_id
            self.res_model = self.server_action.model_id.id
            src = self._getSource(model)
            res["value"]={
                "object_id": "%s,%s" % (model.model,len(src)>0 and src[0] or 0),
                'res_model': model.id}
            res["domain"]={
                "object_id":[('id', 'in', src)]
                }
        return res
    
    
    def write(self, values):
        model_id = values.get("server_action", (len(self)>0 and self[0] or self).server_action.id)
        values["res_model"] = self.env["ir.actions.server"].browse(model_id).model_id.id
        if values.get("object_id", None):
            values["res_id"] = values.get("object_id").split(",")[1]
        res = super(DocRelated, self).write(values)
        model_names = self.mapped("server_action.model_id.model")
        for s in self:
            if s.object_id:
                if s.object_id._name not in model_names:
                    raise UserError(_("Action Model and Working model not the same. %s != %s") % (", ".join(model_names), s.object_id._name))
        return res

    
    def ExecRelated(self):
        for doc_r in self:
            company = doc_r.company_id or self.env.company
            execution = doc_r.contract_id.execution_ids.filtered(lambda x: x.name._name==doc_r.server_action.model_id.model)
            doc_r.with_company(company).with_context({
                'active_ids': execution and execution.mapped('name.id') or [],
                'contract_id': doc_r.contract_id.id,
                'related': doc_r.id,
                }).server_action.run()
            doc_r.autoexec = False
        

    def RelatedExecute(self):
        self.search([('autoexec','=',True), ('contract_id','!=', False)]).ExecRelated()
#         for doc_r in self.search([('autoexec','=',True), ('contract_id','!=', False)]):
#             execution = doc_r.contract_id.execution_ids.filtered(lambda x: x.name._name==doc_r.server_action.model_id.model)
#             doc_r.with_context({
#                 'active_ids': execution and execution.mapped('name.id') or [],
#                 'contract_id': doc_r.contract_id.id,
#                 'related': doc_r.id,
#                 }).server_action.run()
#             doc_r.autoexec = False

class DataSet(models.Model):
    """Key-value metadata storage for smart contracts and elements.

    SCOPE & USAGE:
    ==============
    This model stores typed key-value pairs that can be linked to either:
      1. A smart.contract (attrelation KV)—contract-level metadata
      2. A smart.contract.element (localrelation KV)—element-scoped metadata

    The parser references these via paths like:
      - attrelation.tenant_name → searches contract.related_data_ids by name="tenant_name"
      - localrelation.signature → searches element.attribute_ids by name="signature"

    TYPES:
    ======
    Each KV record stores one type:
      - text: string data
      - float: numeric value
      - datetime: date/time
      - currency: monetary value

    The parser uses the type to format the value correctly (dates, currency symbols).

    CONTRACT_ID FIELD (CRITICAL FIX):
    =================================
    The contract_id field was changed from a read-only related field to a
    directly-writable Many2one field. This enables the parser's attrelation
    creation flow (see _sync_add_placeholders in ContractElement).

    PROBLEM THAT WAS FIXED:
    When the parser called DataSet.create({'contract_id': sc.id, 'name': 'key'}),
    Odoo silently dropped the contract_id value because it was read-only
    (computed from related_id). The record was created but orphaned, never
    appearing in contract.related_data_ids.

    SOLUTION:
    Made contract_id directly writable with auto-derivation logic in create()
    and write() hooks to preserve backward compatibility:
      - If related_id is set and contract_id is not, derive contract_id from
        related_id.contract_id
      - If contract_id is provided directly, use it
      - If neither is set, contract_id defaults to False

    This allows both workflows:
      1. Old: DataSet.create({'related_id': rel_id, ...})  → auto-derives contract_id
      2. New: DataSet.create({'contract_id': sc.id, ...})  → uses directly

    GETDATA LOOKUP FIX:
    ===================
    The getData() method was fixed to return the correct record when multiple
    keys exist. The old pattern:

        rec = self.search(domain, limit=1).filtered(lambda x: x.name==key)

    would search the entire table, limit to 1 record, then filter by name.
    If the wrong record was picked first, it would return None.

    New pattern:

        recs = self.filtered(lambda x: x.name == key)
        if domain:
            recs = recs.filtered_domain(domain)
        return recs[:1]

    Filters by name first within the current recordset, then applies domain.
    This ensures correct record lookup regardless of order.
    """

    _name = "smart.contract.related.data"
    _description = "Smart Contract related documents Data"


    name = fields.Char("Key")
    related_id = fields.Many2one("smart.contract.related", string="Related")
    element_id = fields.Many2one("smart.contract.element", string="Element")
    # Directly-writable stored field with auto-derivation logic in create/write.
    # See class docstring for the fix that made this necessary (parser attrelation flow).
    contract_id = fields.Many2one("smart.contract", store=True, string="Contract")
    company_id = fields.Many2one(
        'res.company',
        string="Company",
        related="contract_id.company_id",
        store=True,
        index=True
    )
    data = fields.Datetime("DateTime")
    number = fields.Monetary("Value Float/Monetary")
    currency_id = fields.Many2one("res.currency", string="Currency")
    text = fields.Text(string="Text")
    number_float = fields.Float('Value')
    type= fields.Selection([
        ('text', 'Text'),
        ('float', 'Float number'),
        ('datetime', 'Date'),
        ('currency', 'Currency')
    ], string='Key type', default='text')

    data_date = fields.Date("Date", compute="_getDate", store=True)
    number_int = fields.Integer("Value Integer", compute="_getInt")

    def default_get(self, field_list):
        res = super().default_get(field_list)
        # poti seta un context in tree/field O2M context="{'default_contract_id': id}"
        if self.env.context.get('active_model') == 'smart.contract':
            res['contract_id'] = self.env.context.get('active_id')
        return res
    
    
    def setData(self, key, data=None, number=None, currency_id=None, text=None):
        rec = self.filtered(lambda x: x.name==key)
        res = False
        if rec:
            up = {}
            if data:
                up["data"] = data
            if isinstance(number, float):
                up["number"] = number
            if isinstance(currency_id, int):
                up["currency_id"] = currency_id
            if isinstance(text, str):
                up["text"] = text
            res = rec.write(up)
        return res
    
    
    def getData(self, key, domain=None):
        # Find within this recordset the entry whose key matches `name`.
        # Previously this did search(domain, limit=1).filtered(name==key), which
        # picked an arbitrary single record first and then filtered by name, so
        # with more than one key it returned the wrong record or nothing.
        recs = self.filtered(lambda x: x.name == key)
        if domain:
            recs = recs.filtered_domain(domain)
        return recs[:1]
    
    
    def getDatas(self, keys=[], domain=[]):
        #domain += [('id','in',list(self._ids))]
        rec = self.search(domain).filtered(lambda x:x.id in list(self._ids))
        res = {"rec": rec, "domain": domain}
        if keys:
            rec = rec.filtered(lambda x: x.name in keys)
        res.update({x.name: x for x in rec})
        return rec, res
    
    @api.model_create_multi
    def create(self, values):
        for vals in values:
            # Preserve the old related behaviour: derive the contract from the
            # related object when a contract wasn't supplied explicitly.
            if not vals.get('contract_id') and vals.get('related_id'):
                vals['contract_id'] = self.env['smart.contract.related'].browse(
                    vals['related_id']).contract_id.id
        res = super(DataSet, self).create(values)
        return res

    def write(self, values):
        # Keep contract_id in sync when the related object changes and the caller
        # didn't set the contract explicitly.
        if 'related_id' in values and 'contract_id' not in values:
            rel = self.env['smart.contract.related'].browse(values['related_id']) \
                if values.get('related_id') else False
            values['contract_id'] = rel.contract_id.id if rel else False
        return super().write(values)
    
    
    @api.depends('data')
    def _getDate(self):
        for s in self:
            s.data_date = s.data.date() if s.data else False

    @api.depends('number')
    def _getInt(self):
        for s in self:
            s.number_int = int(s.number) if s.number else 0