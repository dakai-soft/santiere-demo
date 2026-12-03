from odoo import api, fields, models


class ReportSubcontracting(models.Model):
    _name = "project.task.subcontracting.report"
    _description = "Project Subcontracting Purchase"
    _auto = False
    _rec_name = "product_id"


    product_id = fields.Many2one("product.product", "Product")
    vendor_id = fields.Many2one("res.partner", string="Subcontractor", readonly=True)
    planned_qty = fields.Float("Planned Qty")
    planned_cost = fields.Float("Planned Cost")
    effective_qty = fields.Float("Effective Qty")
    effective_cost = fields.Float("Effective Cost")

    task_id = fields.Many2one("project.task", "Task")
    parent_id = fields.Many2one("project.task", "Parent Task")
    user_ids = fields.Many2many("res.users", string="Responsible", related="task_id.user_ids")
    stage_id = fields.Many2one("project.task.type", "Task Stage")
    project_id = fields.Many2one("project.project", "Project")
    project_status_id = fields.Many2one("project.project.stage", "Project State")
    manager_id = fields.Many2one("res.users", "Project Manager")
    company_id = fields.Many2one("res.company")
    currency_id = fields.Many2one("res.currency",related="project_id.currency_id")    
    # company_currency_id = fields.Many2one("res.currency", string="Company Currency")
    company_currency_id = fields.Many2one("res.currency", related="company_id.currency_id")
 
    planned_cost_company = fields.Monetary(currency_field="company_currency_id", string="Planned Cost (Company)")
    effective_cost_company = fields.Monetary(currency_field="company_currency_id", string="Effective Cost (Company)")

    def _select(self):
        return """
    SELECT
        tp.id as id,
        tp.product_id as product_id,
        tp.planned_qty as planned_qty,
        tp.planned_cost*(-1) as planned_cost,
        tp.effective_qty as effective_qty,
        tp.effective_cost*(-1) as effective_cost,
        pt.id as task_id,
        pt.parent_id as parent_id,
        pt.stage_id as stage_id,

        pp.id as project_id,
        pp.user_id as manager_id,
        pp.stage_id as project_status_id,
        pp.currency_id as currency_id,
        pp.company_id as company_id, 
        
        tp.planned_cost_company as planned_cost_company,
        tp.effective_cost_company as effective_cost_company,
        tp.product_categ_id as product_categ_id,
        tp.product_parent_categ_id as product_parent_categ_id,
        pol.partner_id as vendor_id
    """

    def _from(self):
        return """
            FROM project_task_subcontracting tp
            LEFT JOIN purchase_order_line pol on (pol.id=tp.purchase_order_line_id)
            LEFT JOIN project_task pt on (tp.task_id=pt.id)
            LEFT JOIN project_project pp on (pt.project_id=pp.id)
        """


    @api.model
    def _where(self):
        return '''
        '''

    @property
    def _table_query(self):
        return '%s %s %s' % (self._select(), self._from(), self._where())




class ProjectTaskSubcontractingReportCategory(models.Model):
    _name = "project.task.subcontracting.report"
    _inherit = ["project.task.subcontracting.report", "construction.site.product.category.mixin"]
