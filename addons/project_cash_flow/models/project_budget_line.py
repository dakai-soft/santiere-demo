from odoo import api, fields, models


def cashflow_categories(model):
    """Categoriile liniei de buget, pentru câmpurile care le oglindesc.

    Planul și realizatul trebuie să vorbească aceeași limbă: o categorie
    adăugată pe linia de buget (`selection_add`) apare și pe cont, pe categoria
    de produs și pe linia facturii, fără a fi declarată a doua oară.
    """
    budget_line = model.env['project.cashflow.budget.line']
    return budget_line._fields['category']._description_selection(model.env)


class ProjectCashflowBudgetLine(models.Model):
    _name = 'project.cashflow.budget.line'
    _description = 'Detailed Budget Lines'

    name = fields.Char('Description', required=True)
    task_id = fields.Many2one('project.task', ondelete='cascade')
    # Din sarcină: liniile adăugate în pagina „Cash Flow Planning” a sarcinii
    # nu primesc proiectul din formular, iar fără el nu ajung în raport.
    project_id = fields.Many2one(
        'project.project', compute='_compute_project_id', store=True,
        readonly=False, precompute=True)
    company_id = fields.Many2one(
        related='project_id.company_id', store=True, index=True)
    milestone_id = fields.Many2one('project.milestone')
    date = fields.Date('Planned Date', required=True, index=True)
    # 'equipment' nu exista upstream, dar project_fitout_budget il foloseste ca
    # cheie de tip cost (TIPCOST_KEYS, planned_equipment, budget.control.line).
    # Scos de aici, bucket-ul ramane gol in tacere.
    category = fields.Selection([
        ('labor', 'Labor'),
        ('material', 'Materials'),
        ('equipment', 'Equipment'),
        ('subcon', 'Subcontractors'),
        ('other', 'Other')
    ], string='Category', required=True, default='material')
    # Pozitivă: semnul îl dă `type`.
    amount = fields.Monetary('Planned Amount')
    currency_id = fields.Many2one('res.currency', related='project_id.currency_id')
    type = fields.Selection([
        ('expense', 'Expense'),
        ('income', 'Income'),
    ], required=True, default='expense')

    _amount_positive = models.Constraint(
        'CHECK(amount >= 0)',
        'Suma planificată se introduce pozitivă; tipul (venit/cheltuială) dă semnul.')

    @api.depends('task_id.project_id')
    def _compute_project_id(self):
        # Linia fără sarcină (jalon, proiect) își păstrează proiectul.
        for line in self:
            line.project_id = line.task_id.project_id or line.project_id
