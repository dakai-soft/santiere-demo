from odoo import api, fields, models


class ReportMaterials(models.Model):
    _name = "project.task.product.report"
    _description = "Project Product Purchase"
    _auto = False
    _order = 'create_date desc'
    _rec_name = "product_id"


    def _purchase_selection_state(self):
        return self.env['purchase.order']._fields['state'].selection

    def _task_product_requested_state(self):
        return self.env['project.task.product']._fields['requested_state'].selection

    create_date = fields.Datetime("Create date")
    product_id = fields.Many2one("product.product", "Product")
    task_id = fields.Many2one("project.task", "Task")
    parent_id = fields.Many2one("project.task", "Parent Task")
    user_ids = fields.Many2many("res.users", "Responsible", related="task_id.user_ids")
    stage_id = fields.Many2one("project.task.type", "Task Stage")

    project_id = fields.Many2one("project.project", "Project")
    project_status_id = fields.Many2one("project.project.stage", "Project State")
    manager_id = fields.Many2one("res.users", "Project Manager")

    required_qty = fields.Float("Required Product Quantity")
    planned_qty = fields.Float("Planned Product Quantity")
    purchase_qty = fields.Float("Purchase Product Quantity")
    received_qty = fields.Float("Received Product Quantity")
    billed_qty = fields.Float("Billed Product Quantity")
    
    task_product_id = fields.Many2one("project.task.product", string="Task Product")
    requested_state = fields.Selection(selection=_task_product_requested_state, related="task_product_id.requested_state", string="Requested State")
    state = fields.Selection(selection=_purchase_selection_state, string="State")

    warehouse_id = fields.Many2one("stock.warehouse")

    purchase_user_id = fields.Many2one("res.users", "Purchase User")
    purchase_id = fields.Many2one("purchase.order", "Purchase Order")
    purchase_date = fields.Date("Purchase Date")
    company_id = fields.Many2one("res.company")
    unit_price = fields.Float("Product Unit Price")
    price_subtotal = fields.Float("Product Subtotal Price (No Taxes)")

    project_currency_id = fields.Many2one(related="project_id.pricelist_id.currency_id")
    order_currency_id = fields.Many2one(related="purchase_id.currency_id")
    company_currency_id = fields.Many2one(related="company_id.currency_id", string="Company Currency")

    converted_unit_price = fields.Float(string="Product Unit Price",compute="_compute_currency_values")
    converted_price_subtotal = fields.Float(string="Product Subtotal Price (No Taxes)",compute="_compute_currency_values")

    converted_unit_price_company = fields.Monetary(
        currency_field="company_currency_id",
        string="Product Unit Price (Company)",
        compute="_compute_currency_values",
    )
    converted_price_subtotal_company = fields.Monetary(
        currency_field="company_currency_id",
        string="Product Subtotal Price (Company) (No Taxes)",
        compute="_compute_currency_values",
    )

    @api.depends(
        "unit_price",
        "price_subtotal",
        "order_currency_id",
        "project_currency_id",
        "company_currency_id",
        "purchase_date",
        "company_id",
    )
    def _compute_currency_values(self):
        for r in self:
            r.converted_unit_price = r.unit_price
            r.converted_price_subtotal = r.price_subtotal
            r.converted_unit_price_company = r.unit_price
            r.converted_price_subtotal_company = r.price_subtotal

            if not r.order_currency_id or not r.purchase_date:
                continue

            if r.project_currency_id and r.order_currency_id != r.project_currency_id:
                r.converted_unit_price = r.order_currency_id._convert(
                    r.unit_price,
                    r.project_currency_id,
                    r.company_id,
                    r.purchase_date,
                )

                r.converted_price_subtotal = r.order_currency_id._convert(
                    r.price_subtotal,
                    r.project_currency_id,
                    r.company_id,
                    r.purchase_date,
                )

            if r.company_currency_id and r.order_currency_id != r.company_currency_id:
                r.converted_unit_price_company = r.order_currency_id._convert(
                    r.unit_price,
                    r.company_currency_id,
                    r.company_id,
                    r.purchase_date,
                )

                r.converted_price_subtotal_company = r.order_currency_id._convert(
                    r.price_subtotal,
                    r.company_currency_id,
                    r.company_id,
                    r.purchase_date,
                )


    def _select(self):
        return """
    SELECT
        tpp.id as id,
        tpp.create_date as create_date,
        tp.product_id as product_id,
        tp.id as task_product_id,
        --tp.requested_state as requested_state,
        pt.id as task_id,
        pt.parent_id as parent_id,
        pt.stage_id as stage_id,

        pp.id as project_id,
        pp.user_id as manager_id,
        pp.stage_id as project_status_id,

        pol.price_unit as unit_price,
        pol.price_subtotal as price_subtotal,

        tp.planned_qty as required_qty,
        tpp.planned_qty as planned_qty,
        tpp.purchase_qty as purchase_qty,
        tpp.received_qty as received_qty,
        tpp.billed_qty as billed_qty,
        tpp.state as state,
        tpp.warehouse_id as warehouse_id,

        po.id as purchase_id,
        po.user_id as purchase_user_id,
        DATE(po.date_order) as purchase_date,

        tpp.company_id as company_id,
        tp.product_categ_id as product_categ_id,
        tp.product_parent_categ_id as product_parent_categ_id
    """

    def _from(self):
        return """
            FROM project_task_product_purchase tpp
            LEFT JOIN project_task_product tp ON (tpp.task_product_id = tp.id)
            LEFT JOIN purchase_order_line pol ON (tpp.purchase_order_line_id = pol.id)
            LEFT JOIN purchase_order po ON (po.id=pol.order_id)
            LEFT JOIN project_task pt ON (pt.id=tpp.task_id)
            LEFT JOIN project_project pp ON (pp.id = tpp.project_id)
        """

    def _subcontracting_categ_sql(self):
        """The category columns of the subcontracting lines, if their module keeps them."""
        if "project.task.subcontracting" in self.env \
                and "product_categ_id" in self.env["project.task.subcontracting"]._fields:
            return "ts.product_categ_id AS product_categ_id, ts.product_parent_categ_id AS product_parent_categ_id"
        return "NULL::integer AS product_categ_id, NULL::integer AS product_parent_categ_id"

    def _union(self):
        return """
    UNION ALL
    
    SELECT
        (-1000000000 - ts.id) AS id,
        ts.create_date AS create_date,
        ts.product_id AS product_id,
        NULL AS task_product_id,
        pt.id AS task_id,
        pt.parent_id AS parent_id,
        pt.stage_id AS stage_id,

        pp.id AS project_id,
        pp.user_id AS manager_id,
        pp.stage_id AS project_status_id,

        pol.price_unit AS unit_price,
        pol.price_subtotal AS price_subtotal,
    
        ts.planned_qty AS required_qty,
        ts.planned_qty AS planned_qty,
        0 AS purchase_qty,
        0 AS received_qty,
        ts.effective_qty AS billed_qty,

        po.state AS state,
        NULL AS warehouse_id,

        po.id as purchase_id,
        po.user_id as purchase_user_id,
        DATE(po.date_order) as purchase_date,

        ts.company_id AS company_id,
        %(subcontracting_categ)s

        FROM project_task_subcontracting ts
        LEFT JOIN project_task pt
            ON pt.id = ts.task_id
        LEFT JOIN project_project pp
            ON pp.id = pt.project_id

        LEFT JOIN purchase_order_line pol 
            ON (ts.purchase_order_line_id = pol.id)
        LEFT JOIN purchase_order po 
            ON (po.id=pol.order_id)
    """ % {"subcontracting_categ": self._subcontracting_categ_sql()}


    @api.model
    def _where(self):
        return '''
        '''
        #    WHERE move.move_type IN ('out_invoice', 'out_refund', 'in_invoice', 'in_refund', 'out_receipt', 'in_receipt')
        #        AND line.account_id IS NOT NULL
        #        AND NOT line.exclude_from_invoice_tab

    @property
    def _table_query(self):
        return '%s %s %s %s' % (self._select(), self._from(), self._union(), self._where())