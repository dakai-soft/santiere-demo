from odoo import api, models, fields, _


class DocRelated(models.Model):

    _name = "smart.contract.related.template"
    _description = "Smart Contract template related"


    res_model = fields.Many2one("ir.model", string="Model Data")
    res_id = fields.Integer(string="Model ID")
    contract_id = fields.Many2one("smart.contract.template", string="Contract Id")
    name = fields.Many2one("smart.contract.template.element", string="Element Contract")
    server_action = fields.Many2one("ir.actions.server", string="Server Action", required=True)
    autoexec = fields.Boolean(string="Auto Execution")
    racursiv = fields.Boolean(string="Racursive Execution")
    exec_date = fields.Datetime(string="Execution Date")
    aditional_data_ids = fields.One2many("smart.contract.related.template.data", "related_id", string="Data Set")

    def _resolve_default_contract_id(self):
        """Recuperează șablonul-părinte din context, ca liniile adăugate în
        one2many-ul de pe șablon să păstreze legătura `contract_id`."""
        contract_id = self.env.context.get('default_contract_id')
        if not contract_id and self.env.context.get('active_model') == 'smart.contract.template':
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


class DataSet(models.Model):
    _name = "smart.contract.related.template.data"
    _description = "Smart Contract template related data"

    
    name = fields.Char("Key")
    related_id = fields.Many2one("smart.contract.related.template", string="Related")
    element_id = fields.Many2one("smart.contract.template.element", string="Element")
    data = fields.Datetime("Date")
    number = fields.Monetary("Value")
    number_float = fields.Float('Value')
    currency_id = fields.Many2one("res.currency", string="Currency")
    text = fields.Text(string="Text")
    type= fields.Selection([
        ('text', 'Text'),
        ('float', 'Float number'),
        ('datetime', 'Date'),
        ('currency', 'Currency')
    ], string='Key type', default='text')
