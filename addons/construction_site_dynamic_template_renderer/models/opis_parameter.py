from odoo import models, fields, api

class OPISParameter(models.Model):
    _name = 'opis.parameter'
    _description = 'Parameter Opis'

    name = fields.Char(string="Document name")
    denumire_document_opis = fields.Char(string="Document name Opis")
    prefix_document = fields.Char(string="Document prefix")
    cod_document = fields.Char(string="Document code")
    data_document = fields.Date(string="Document data")
    document_sablon_id = fields.Many2one('ir.attachment', string="Document template")
    task_id = fields.Many2one(
        comodel_name='project.task',
        string="Task",
        ondelete='cascade'
    )
    company_id = fields.Many2one(
        "res.company", related="task_id.company_id", store=True, index=True)