# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _


class ProjectProject(models.Model):
    _inherit = "project.project"

    invoice_product_id = fields.Many2one(
        "product.product", string="Produs de facturat",
        help="Produsul implicit folosit pe liniile de factură generate din "
             "situații/deconturi când linia nu are un articol propriu. "
             "Cota de TVA a facturii se determină din taxele acestui produs "
             "(ex. execuții cu TVA 11% vs 21%).",
    )

    deviz_ids = fields.One2many("construction.deviz", "project_id", string="Devize")
    deviz_count = fields.Integer(compute="_compute_construction_doc_count")
    work_statement_ids = fields.One2many(
        "construction.work.statement", "project_id", string="Situații de Lucrări"
    )
    work_statement_count = fields.Integer(compute="_compute_construction_doc_count")

    @api.depends("deviz_ids", "work_statement_ids")
    def _compute_construction_doc_count(self):
        Deviz = self.env["construction.deviz"]
        Statement = self.env["construction.work.statement"]
        for project in self:
            project.deviz_count = Deviz.search_count(
                [("project_id", "=", project.id)]
            )
            project.work_statement_count = Statement.search_count(
                [("project_id", "=", project.id)]
            )

    def action_open_deviz(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Devize"),
            "res_model": "construction.deviz",
            "view_mode": "list,form",
            "domain": [("project_id", "=", self.id)],
            "context": {"default_project_id": self.id},
        }

    def action_open_work_statements(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Situații de Lucrări"),
            "res_model": "construction.work.statement",
            "view_mode": "list,form",
            "domain": [("project_id", "=", self.id)],
            "context": {"default_project_id": self.id},
        }

    def action_generate_deviz(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Generate Deviz"),
            "res_model": "construction.deviz.generate.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_project_id": self.id},
        }
