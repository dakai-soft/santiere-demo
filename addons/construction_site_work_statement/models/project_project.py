# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import api, fields, models, _


class ProjectProject(models.Model):
    _inherit = "project.project"

    invoice_product_id = fields.Many2one(
        "product.product", string="Invoicing Product",
        help="Default product used on the invoice lines generated from "
             "statements/settlements when the line has no article of its own. "
             "The invoice VAT rate is determined from this product's taxes "
             "(e.g. works with 11% vs 21% VAT).",
    )

    deviz_ids = fields.One2many("construction.deviz", "project_id", string="Estimates")
    deviz_count = fields.Integer(
        string="Estimate Count", compute="_compute_construction_doc_count"
    )
    work_statement_ids = fields.One2many(
        "construction.work.statement", "project_id", string="Work Statements"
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
            "name": _("Estimates"),
            "res_model": "construction.deviz",
            "view_mode": "list,form",
            "domain": [("project_id", "=", self.id)],
            "context": {"default_project_id": self.id},
        }

    def action_open_work_statements(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Work Statements"),
            "res_model": "construction.work.statement",
            "view_mode": "list,form",
            "domain": [("project_id", "=", self.id)],
            "context": {"default_project_id": self.id},
        }

    def action_generate_deviz(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Generate Estimate"),
            "res_model": "construction.deviz.generate.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_project_id": self.id},
        }
