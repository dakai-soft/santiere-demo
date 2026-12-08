from odoo import models, fields, api

class Project(models.Model):
    _inherit = 'project.project'

    cashflow_report_ids = fields.One2many(
        'project.cash.flow.report',
        'project_id',
        string='Cash Flow Lines'
    )

    budget_line_ids = fields.One2many(
        'project.cashflow.budget.line',
        'project_id',
        string='Planned Budget Lines'
    )

    # Varianta upstream declara compute="_compute_currency_id", metoda care nu
    # exista nicaieri in repo, si pune currency_field pe un Float (parametru de
    # Monetary, inert pe Float). Se pastreaza varianta noastra. Compute-ul
    # `_compute_currency_id` (din `project`) ramane mostenit, suprascris mai jos.
    currency_id = fields.Many2one('res.currency', string="Currency", store=True, readonly=False,
                                  default=lambda self: self.env.company.currency_id,
                                  export_string_translation=False)

    invoiced_revenue = fields.Monetary(string="Invoiced Revenue", currency_field='currency_id',)

    invoiced_expense = fields.Monetary(string="Invoiced Expense", currency_field='currency_id',)

    total_planned_revenue = fields.Monetary(compute='_compute_cashflow_totals')
    total_planned_expense = fields.Monetary(compute='_compute_cashflow_totals')

    cash_flow_display = fields.Boolean()

    def _compute_currency_id(self):
        # Upstream rescrie moneda cu cea a companiei la orice schimbare de
        # companie: o monedă aleasă (EUR pe o firmă în RON) se pierdea pe
        # tăcute. Se calculează doar unde lipsește.
        super(Project, self.filtered(lambda p: not p.currency_id))._compute_currency_id()

    def _compute_cashflow_totals(self):
        for project in self:
            data = self.env['project.cash.flow.report'].read_group(
                [('project_id', '=', project.id)],
                ['planned', 'flow_type'],
                ['flow_type']
            )
            project.total_planned_revenue = sum(d['planned'] for d in data if d['flow_type'] == 'in')
            project.total_planned_expense = abs(sum(d['planned'] for d in data if d['flow_type'] == 'out'))

    def action_view_cashflow(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Cash Flow Project',
            'res_model': 'project.cash.flow.report',
            'view_mode': 'pivot,graph,list',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }

    def _get_analytic_lines(self, project):
        """Liniile analitice ale proiectului, printr-un domeniu indexat.

        Înainte: `search([])` peste `account.analytic.line` — cel mai mare tabel
        din bază — filtrat apoi în Python, de trei ori pe proiect, dintr-un cron.
        Timeout garantat în producție.

        Filtrul din Python era și incorect: `analytic_id in distribution` caută
        cheia exactă, iar pe Odoo 17+ cheile sunt COMPUSE — o linie distribuită
        pe două planuri are cheia `"12,45"`. Căutarea după `"12"` nu o găsea.
        Deci raportul rata tăcut exact liniile distribuite pe mai multe planuri,
        adică exact ce producea taxonomia veche.

        `account_id` este coloana de plan a liniei analitice, indexată: o
        singură interogare, corectă prin construcție.
        """
        if not project.account_id:
            return self.env['account.analytic.line']
        return self.env['account.analytic.line'].search([
            ('account_id', '=', project.account_id.id),
        ])

    def compute_invoiced_revenue(self, projects):
        self._compute_invoiced_by_flow(projects, 'in', 'invoiced_revenue')

    def compute_invoiced_expense(self, projects):
        self._compute_invoiced_by_flow(projects, 'out', 'invoiced_expense')

    def _compute_invoiced_by_flow(self, projects, flow_type, fname):
        """Venitul sau cheltuiala facturate, după document
        (`_analytic_flow_type`), nu după semnul sumei."""
        for project in projects:
            if not project.account_id:
                project[fname] = 0.0
                continue
            analytic_id = str(project.account_id.id)
            lines = self._get_analytic_lines(project).filtered(
                lambda line: self._analytic_flow_type(line) == flow_type)
            project[fname] = sum(
                project._get_distributed_amount(line, analytic_id, project.currency_id)
                for line in lines
            )

    @api.model
    def _analytic_flow_type(self, line):
        """Sensul liniei analitice: 'in' (venit) sau 'out' (cheltuială).

        Aceeași regulă ca în raport (`project.cash.flow.report._flow_type_sql`),
        ține-le sincronizate:

        1. documentul: de vânzare (factură, notă de credit, chitanță client) →
           'in'; de achiziție (factură, rambursare, chitanță furnizor) → 'out';
        2. altfel (notă contabilă), grupul contului liniei de jurnal: venituri →
           'in', cheltuieli → 'out';
        3. altfel (pontaj, linie manuală), semnul.

        Semnul sumei rămâne: nota de credit client și deducerea avansului scad
        venitul, rambursarea furnizorului scade cheltuiala.
        """
        move_line = line.move_line_id
        if move_line.move_id.is_sale_document(include_receipts=True):
            return 'in'
        if move_line.move_id.is_purchase_document(include_receipts=True):
            return 'out'
        group = move_line.account_id.internal_group
        if group in ('income', 'expense'):
            return 'in' if group == 'income' else 'out'
        return 'in' if line.amount > 0 else 'out'

    def _get_distributed_amount(self, line, analytic_id, project_currency):
        amount = self._analytic_amount_in_currency(line, project_currency)

        if not line.analytic_distribution:
            return amount

        percentage = self._distribution_percentage(line, analytic_id)
        if not percentage:
            return 0.0

        return amount * percentage / 100

    @api.model
    def _analytic_amount_in_currency(self, line, currency):
        """Suma liniei analitice în `currency`.

        Aceeași regulă ca în raport (`project.cash.flow.report._invoiced_amount_sql`),
        ține-le sincronizate:

        1. documentul e emis în `currency` → suma exactă din document, cu
           cota analitică și semnul liniei: `amount * amount_currency / balance`;
        2. moneda companiei e `currency` → `amount`;
        3. altfel, conversie din moneda companiei la cursul din data liniei.

        Fără rotunjire pe linie, ca în SQL: se rotunjește doar totalul.
        """
        move_line = line.move_line_id
        if move_line.currency_id == currency and move_line.balance:
            return line.amount * move_line.amount_currency / move_line.balance
        if line.currency_id == currency:
            return line.amount
        return line.currency_id._convert(
            line.amount, currency, line.company_id, line.date, round=False)

    @api.model
    def _distribution_percentage(self, line, analytic_id):
        """Procentul care revine unui cont, cu chei compuse.

        Pe Odoo 17+, `analytic_distribution` are chei compuse — câte un cont
        per plan, separate prin virgulă: `{"12,45": 100.0}` înseamnă 100% către
        contul 12 dintr-un plan ȘI către 45 din altul.

        Un `.get("12")` întoarce zero pe o astfel de cheie, deși contul 12 chiar
        e acolo. De aceea se caută în părțile cheii, nu în cheia întreagă.
        """
        total = 0.0
        for key, percentage in (line.analytic_distribution or {}).items():
            if analytic_id in str(key).split(','):
                total += percentage
        return total

    def action_refresh_invoiced_amounts(self):
        self.compute_invoiced_revenue(self)
        self.compute_invoiced_expense(self)

    def _cron_refresh_invoiced_amounts(self):
        # Numai proiectele care au cont analitic: pentru restul, ambele metode
        # ies imediat cu zero, iar parcurgerea lor e muncă în gol.
        projects = self.env['project.project'].search([('account_id', '!=', False)])
        self.compute_invoiced_revenue(projects)
        self.compute_invoiced_expense(projects)
