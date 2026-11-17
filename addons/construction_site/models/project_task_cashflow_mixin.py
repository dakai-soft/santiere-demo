# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from collections import defaultdict

from odoo import fields, models


class ProjectTaskCashflowMixin(models.AbstractModel):
    """Resursă de sarcină oglindită în cash flow de o linie de cheltuială.

    Data și suma liniei se calculează pe ``project.cashflow.budget.line``
    (``_compute_date`` / ``_compute_amount``), din ``_cashflow_date`` și din
    costul planificat al resursei. Aici rămân crearea liniei și câmpurile ei
    descriptive. Modelul care folosește mixinul declară categoria, câmpul prin
    care linia îl referă și câmpurile cu costul și data planificate.
    """

    _name = "project.task.cashflow.mixin"
    _description = "Resursă de sarcină cu linie de cash flow"

    _cashflow_category = None
    _cashflow_link_field = None
    _cashflow_amount_field = "planned_cost"
    # Data proprie a resursei; None când resursa se planifică pe sarcină.
    _cashflow_date_field = "planned_date"

    budget_line_id = fields.Many2one(
        "project.cashflow.budget.line", copy=False, ondelete="cascade"
    )

    def _cashflow_name(self):
        self.ensure_one()
        return self.display_name

    def _cashflow_amount(self):
        self.ensure_one()
        return self[self._cashflow_amount_field]

    def _cashflow_date(self):
        """Data costului în cash flow: data planificată a resursei, altfel
        ziua planificată a sarcinii; ``None`` când nu există niciuna."""
        self.ensure_one()
        own = self._cashflow_date_field and self[self._cashflow_date_field]
        return own or self.task_id._planned_day()

    def _prepare_budget_line_values(self):
        self.ensure_one()
        return {
            "name": self._cashflow_name(),
            "task_id": self.task_id.id,
            "project_id": self.task_id.project_id.id,
            "category": self._cashflow_category,
            "type": "expense",
            self._cashflow_link_field: self.id,
        }

    def _create_budget_lines(self):
        # Linia oglindește resursa: cine poate adăuga resursa (ex. un
        # achizitor, din linia comenzii) nu are nevoie de drepturi pe cash flow.
        lines = self.env["project.cashflow.budget.line"].sudo()
        for rec in self:
            rec.budget_line_id = lines.create({
                **rec._prepare_budget_line_values(),
                # data de azi doar cât timp nici resursa, nici sarcina nu au dată
                "date": rec._cashflow_date() or fields.Date.context_today(rec),
            })

    def _sync_budget_lines(self):
        # Doar ce s-a schimbat: o rescriere a sarcinii ar recalcula data, deci
        # ar pierde o dată corectată manual pe linie la orice modificare.
        for rec in self.filtered("budget_line_id"):
            line = rec.budget_line_id.sudo()
            changed = {
                fname: value
                for fname, value in rec._prepare_budget_line_values().items()
                if line._fields[fname].convert_to_write(line[fname], line) != value
            }
            if changed:
                line.write(changed)

    def unlink(self):
        # Linia cade de regulă în cascadă cu resursa; ce rămâne se șterge cu
        # sudo, ca la creare: dreptul de a șterge resursa e verificat de ORM.
        lines = self.budget_line_id.sudo()
        res = super().unlink()
        lines.exists().unlink()
        return res

    def _fix_budget_line_dates(self):
        """Readuce liniile de cash flow la data din ``_cashflow_date``.

        Pentru migrarea liniilor datate cu ziua ultimei modificări. Liniile
        fără dată planificată (nici pe resursă, nici pe sarcină) rămân cum
        sunt. Întoarce numărul liniilor corectate.
        """
        by_date = defaultdict(list)
        for rec in self.filtered("budget_line_id"):
            date = rec._cashflow_date()
            if date and rec.budget_line_id.date != date:
                by_date[date].append(rec.budget_line_id.id)
        lines = self.env["project.cashflow.budget.line"].sudo()
        for date, ids in by_date.items():
            lines.browse(ids).write({"date": date})
        moved = lines.browse([line_id for ids in by_date.values() for line_id in ids])
        moved._release_cashflow_notifications()
        return len(moved)
