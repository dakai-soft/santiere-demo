# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from . import numbers

ToArabic, ToRoman = numbers.ToArabic, numbers.ToRoman



class TemplateContract(models.Model):

    _name = "smart.contract.template"
    _description = "Smart contract template"


    name = fields.Char(string="Name")
    regulation_id = fields.Many2one("smart.contract.regulation", string="Contract Set", domain="[('company_id', '=', company_id)]")
    customer_id = fields.Many2one(comodel_name="res.partner", string="Custommer")
    company_id = fields.Many2one(comodel_name='res.company', string="Supplier", required=True, default=lambda self: self.env.company)
    child_ids = fields.One2many(comodel_name="smart.contract.template", inverse_name="parent_id",
                                string="Contract Addendums", copy=True)
    # Mirror of ``smart.contract.parent_id``: the parent of a template is always
    # a contract template, never an addendum template and never an annex
    # template (an annex template belongs to its contract template through its
    # own link - see ``smart_contract_annex``).
    parent_id = fields.Many2one(comodel_name="smart.contract.template", string="Contract Parent", ondelete="cascade",
                                domain=[('document_type', '=', 'contract')])
    document_type = fields.Selection(selection=[("contract", "Contract"), ("act", "Contract Addendum")],
                                     string="Document Type", default="contract", required=True)
    elemente_ids = fields.One2many(comodel_name="smart.contract.template.element",
                                   inverse_name="template_id", string="Articles", copy=True)
    # stages_ids = fields.Many2many(comodel_name="project.stage", string="Etape")
    related_object_ids = fields.One2many("smart.contract.related.template", "contract_id", string="Contract Related Objects", copy=True)
    type = fields.Selection([
        ('custommer','Custommer'),
        ('supplier','Supplier'),
        ('undefined', "Undefined")], string="Contract Type", default="custommer")

    def reNumber(self):
        return self.elemente_ids.reNumber()

class TemplateContractElement(models.Model):
    """Template element with support for declarative sc-var variables.

    SCOPE:
    ======
    This model represents a reusable template element (chapter, article, paragraph)
    that can be instantiated into ContractElement records for individual contracts.
    Templates can embed variables using the same <span class="sc-var"> format as
    ContractElement, but in a reusable template context.

    VARIABLES IN TEMPLATES:
    =======================
    Template text fields support the same declarative syntax as ContractElement:

        <span class="sc-var sc-var--pull" data-sens="pull"
              data-name="contract.partner_id.name" data-type="text">[Customer]</span>

    When a contract is instantiated from this template, these variables are
    preserved in the resulting ContractElement records. At runtime, the
    ContractElement parser resolves them against the specific contract's data.

    EXAMPLE WORKFLOW:
    =================
    1. Admin creates a TemplateContractElement with variables:
       "The tenant {{attrelation.tenant_name}} shall pay rent..."

    2. Admin creates a ContractElement from the template.

    3. When the contract is viewed, ContractElement._parse() resolves
       "attrelation.tenant_name" against the actual contract's KV data.

    HTML SANITIZATION:
    ==================
    The text field uses sanitize_attributes=False to preserve data-* metadata
    (data-sens, data-name, data-type) through Odoo's HTML sanitizer. This ensures
    variables survive:
      - Template editing and storage
      - Copy/paste operations
      - Export and re-import workflows
      - Template inheritance and chaining

    See ContractElement docstring for full variable namespace documentation.
    """

    _name = "smart.contract.template.element"
    _description = "Smart Contract Template element"


    name = fields.Char(string="Name")
    numar = fields.Char(string="Number", store=True)
    tip = fields.Selection([("capitol", "Chapter"), ("articol", "Article"), ("alineat", "Paragraph")], string="Type")
    # See ContractElement.text: keep sc-var data-* markers through sanitization.
    text = fields.Html(string="Content", sanitize_attributes=False)
    child_ids = fields.One2many(comodel_name="smart.contract.template.element",
                                inverse_name="parent_id", string="SubElements", copy=True)
    parent_id = fields.Many2one(comodel_name="smart.contract.template.element", string="Parent", ondelete="cascade")
    template_id = fields.Many2one(comodel_name="smart.contract.template", string="Template", ondelete="cascade")
    attribute_ids = fields.One2many("smart.contract.related.template.data", "element_id", "Element Attributes")
    order = fields.Integer(string='Order')
 

    def CapCr(self):
        for i in range(1000):
            rmn = ToRoman(i + 1).roman
            yield _("Cap.%s") % (rmn,)

    def ArtCr(self):
        for i in range(1000):
            yield _("Art.%s") % (i + 1,)

    def AlinCr(self):
        for i in range(ord('a'), ord('z') + 1):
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
    
    def unlink(self):
        for s in self:
            s.child_ids.unlink()
        return models.Model.unlink(self)

    
    def write(self, values):
        if values.get('child_ids', None):
            i = 0
            for index, e in enumerate(values.get('child_ids')):
                i += 1
                if(isinstance(values["child_ids"][index][2], dict)):
                    values["child_ids"][index][2]["order"] = i
                elif e[0]==4:
                    values["child_ids"][index]=[1, e[1], {"order": i}]
                elif e[0] in (2, 3, 5, 6):
                    i -= 1
        res = super(TemplateContractElement, self).write(values)
        return res

    @api.model_create_multi
    def create(self, values):
        for value in values:
            if 'order' not in value:
                tip = value.get('tip')
                if 'parent_id' in value and value.get('parent_id'):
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
        res = super(TemplateContractElement, self).create(values)
        res.template_id.reNumber()
        return res
    
    
    def default_get(self, fields=["tip", "parent_id", "contract_id"]):
        res = super(TemplateContractElement, self).default_get(fields)
        setlist = ['contract', 'capitol', 'articol', 'alineat']
        if self.env.context.get('type', None):
            nextItem = setlist.index(self.env.context.get('type', None))
            res["tip"] = len(setlist)==nextItem+1 and setlist[-1] or setlist[nextItem+1]
        if self.env.context.get("element", None):
            res["parent_id"] = self.env.context.get("element")
        return res
