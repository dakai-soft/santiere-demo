# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from odoo.tools.safe_eval import safe_eval


class ConstructionBookRule(models.Model):
    """Which attachments become documents of the construction book: set by the implementer.

    A rule takes the attachments of the records of a model (the site, its tasks, the stock
    receptions...) that belong to the site, and proposes them to the book, on the task found
    on the record."""

    _name = "construction.book.rule"
    _description = "Construction Book Rule"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", help="Empty: every company.")
    model_id = fields.Many2one(
        "ir.model", string="Source", required=True, ondelete="cascade",
        domain=[("transient", "=", False)],
        help="The records whose attachments go into the book.")
    model_name = fields.Char(related="model_id.model", store=True)
    domain = fields.Char(
        default="[]", required=True,
        help="Only the records matching this domain (e.g. the receptions: incoming pickings).")
    project_path = fields.Char(
        string="Path to the Site", required=True, default="project_id",
        help="Field path from the record to its site (project), e.g. project_id or "
             "move_ids.task_id.project_id. On the site itself: id.")
    task_path = fields.Char(
        string="Path to the Task",
        help="Field paths from the record to its task, separated by commas; the first found "
             "is taken (e.g. move_ids.task_id, move_ids.task_product_ids.task_id). On a task: id.")
    name_filter = fields.Char(
        string="File Name Contains",
        help="Only the attachments whose name contains this text (case insensitive).")
    chapter_id = fields.Many2one("construction.book.chapter", string="Chapter")
    type_ids = fields.Many2many("construction.book.type", string="Book Types", help="Empty: every type.")
    requirement_id = fields.Many2one(
        "construction.book.requirement", string="Fulfils",
        help="The documents found fulfil this required document of the book (e.g. the reception reports).")
    include_default = fields.Boolean(
        string="Included by Default", default=True,
        help="The documents found are included in the book until the site manager excludes them.")

    @api.constrains("model_id", "domain", "project_path", "task_path")
    def _check_paths(self):
        for rule in self:
            Model = self.env[rule.model_name]
            try:
                Model.search_count(rule._source_domain(self.env["project.project"]), limit=1)
            except Exception as error:
                raise ValidationError(_("Rule %(rule)s: invalid domain or path to the site (%(error)s).",
                                        rule=rule.name, error=error)) from error
            for path in rule._task_paths():
                if path != "id" and not Model._fields.get(path.split(".")[0]):
                    raise ValidationError(_("Rule %(rule)s: %(path)s is not a field of %(model)s.",
                                            rule=rule.name, path=path, model=rule.model_name))

    def _task_paths(self):
        return [path.strip() for path in (self.task_path or "").split(",") if path.strip()]

    def _source_domain(self, project):
        self.ensure_one()
        return Domain(safe_eval(self.domain or "[]")) & Domain(self.project_path, "in", project.ids)

    def _source_records(self, project):
        self.ensure_one()
        return self.env[self.model_name].with_context(active_test=False).search(self._source_domain(project))

    def _record_task(self, record):
        """The task of ``record``: the first path that gives one."""
        self.ensure_one()
        if record._name == "project.task" and "id" in self._task_paths():
            return record
        for path in self._task_paths():
            if path == "id":
                continue
            tasks = record.mapped(path)
            if tasks and tasks._name == "project.task":
                return tasks[:1]
        return self.env["project.task"]

    def _attachments(self, records):
        self.ensure_one()
        domain = Domain([("res_model", "=", self.model_name), ("res_id", "in", records.ids),
                         ("construction_book_output", "=", False)])
        if self.name_filter:
            domain &= Domain("name", "ilike", self.name_filter)
        return self.env["ir.attachment"].search(domain, order="create_date, id")
