# Copyright 2026 Dakai SOFT SRL
# License OPL-1 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import fields, models, tools


class ConstructionSiteBillingReport(models.Model):
    """Progressive-billing reporting view for construction sites.

    One row per construction-site task, aggregating the three progressive
    dimensions introduced by ``construction_site_work_statement``:

    * ``deviz_contracted`` — contracted value from confirmed devize;
    * ``executed_cumulated`` — value executed to date (from work statements);
    * ``invoiced`` — value already invoiced (posted customer invoices);

    and their derived gaps (remaining to execute / to invoice, and the
    executed-but-not-yet-invoiced WIP). Amounts are exposed both in project
    currency and, for cross-project aggregation, in company currency (RON)
    via the latest currency rate.
    """

    _name = "construction.site.billing.report"
    _description = "Construction Site Billing Progress Report"
    _auto = False
    _rec_name = "task_id"

    task_id = fields.Many2one("project.task", readonly=True)
    project_id = fields.Many2one("project.project", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    company_id = fields.Many2one("res.company", readonly=True)
    currency_id = fields.Many2one("res.currency", readonly=True)
    company_currency_id = fields.Many2one(
        "res.currency", string="Company Currency", readonly=True
    )

    # Project-currency figures (accurate per project, do not sum across
    # different project currencies).
    deviz_contracted = fields.Monetary(
        currency_field="currency_id", string="Contracted (Estimate)", readonly=True
    )
    executed_cumulated = fields.Monetary(currency_field="currency_id", readonly=True)
    invoiced = fields.Monetary(currency_field="currency_id", readonly=True)
    remaining_to_invoice = fields.Monetary(currency_field="currency_id", readonly=True)
    remaining_to_execute = fields.Monetary(currency_field="currency_id", readonly=True)
    executed_not_invoiced = fields.Monetary(
        currency_field="currency_id", string="Executed Not Invoiced", readonly=True
    )

    # Company-currency (RON) figures, aggregatable across project currencies.
    deviz_contracted_company = fields.Monetary(
        currency_field="company_currency_id", string="Contracted (Company)",
        readonly=True,
    )
    executed_cumulated_company = fields.Monetary(
        currency_field="company_currency_id", string="Executed (Company)",
        readonly=True,
    )
    invoiced_company = fields.Monetary(
        currency_field="company_currency_id", string="Invoiced (Company)",
        readonly=True,
    )
    remaining_to_invoice_company = fields.Monetary(
        currency_field="company_currency_id", string="Remaining to Invoice (Company)",
        readonly=True,
    )
    remaining_to_execute_company = fields.Monetary(
        currency_field="company_currency_id", string="Remaining to Execute (Company)",
        readonly=True,
    )
    executed_not_invoiced_company = fields.Monetary(
        currency_field="company_currency_id", string="Executed Not Invoiced (Company)",
        readonly=True,
    )

    def _select(self):
        # Factor converting a project-currency amount into the company
        # currency, using the latest rate of the project currency (the company
        # currency's rate is 1). Falls back to 1.0 (identity) when currencies
        # match or no rate is defined.
        f = """
            COALESCE((
                SELECT 1.0 / NULLIF(rr.rate, 0)
                FROM res_currency_rate rr
                WHERE rr.currency_id = p.currency_id
                  AND (rr.company_id = p.company_id OR rr.company_id IS NULL)
                ORDER BY rr.name DESC
                LIMIT 1
            ), 1.0)
        """
        return """
            SELECT
                t.id AS id,
                t.id AS task_id,
                t.project_id AS project_id,
                p.partner_id AS partner_id,
                p.company_id AS company_id,
                p.currency_id AS currency_id,
                t.company_currency_id AS company_currency_id,
                COALESCE(dev.amount, 0.0) AS deviz_contracted,
                COALESCE(exe.amount, 0.0) AS executed_cumulated,
                COALESCE(inv.amount, 0.0) AS invoiced,
                COALESCE(dev.amount, 0.0) - COALESCE(inv.amount, 0.0)
                    AS remaining_to_invoice,
                COALESCE(dev.amount, 0.0) - COALESCE(exe.amount, 0.0)
                    AS remaining_to_execute,
                COALESCE(exe.amount, 0.0) - COALESCE(inv.amount, 0.0)
                    AS executed_not_invoiced,
                COALESCE(dev.amount, 0.0) * {f} AS deviz_contracted_company,
                COALESCE(exe.amount, 0.0) * {f} AS executed_cumulated_company,
                COALESCE(inv.amount, 0.0) * {f} AS invoiced_company,
                (COALESCE(dev.amount, 0.0) - COALESCE(inv.amount, 0.0)) * {f}
                    AS remaining_to_invoice_company,
                (COALESCE(dev.amount, 0.0) - COALESCE(exe.amount, 0.0)) * {f}
                    AS remaining_to_execute_company,
                (COALESCE(exe.amount, 0.0) - COALESCE(inv.amount, 0.0)) * {f}
                    AS executed_not_invoiced_company
        """.format(f=f)

    def _from(self):
        return """
            FROM project_task t
            JOIN project_project p ON p.id = t.project_id
            LEFT JOIN (
                SELECT dl.task_id, SUM(dl.amount) AS amount
                FROM construction_deviz_line dl
                JOIN construction_deviz d ON d.id = dl.deviz_id
                WHERE d.state = 'confirmed'
                GROUP BY dl.task_id
            ) dev ON dev.task_id = t.id
            LEFT JOIN (
                SELECT wl.task_id, SUM(wl.amount_period) AS amount
                FROM construction_work_statement_line wl
                JOIN construction_work_statement w ON w.id = wl.statement_id
                WHERE w.state <> 'cancel'
                GROUP BY wl.task_id
            ) exe ON exe.task_id = t.id
            LEFT JOIN (
                SELECT aml.task_id,
                    SUM(CASE WHEN m.move_type = 'out_invoice' THEN aml.price_subtotal
                             WHEN m.move_type = 'out_refund' THEN -aml.price_subtotal
                             ELSE 0.0 END) AS amount
                FROM account_move_line aml
                JOIN account_move m ON m.id = aml.move_id
                WHERE m.state = 'posted'
                  AND m.move_type IN ('out_invoice', 'out_refund')
                  AND aml.display_type = 'product'
                GROUP BY aml.task_id
            ) inv ON inv.task_id = t.id
        """

    def _where(self):
        return " WHERE t.is_construction_site = TRUE "

    @property
    def _table_query(self):
        return "%s %s %s" % (self._select(), self._from(), self._where())

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(
            "CREATE OR REPLACE VIEW %s AS (%s)" % (self._table, self._table_query)
        )
