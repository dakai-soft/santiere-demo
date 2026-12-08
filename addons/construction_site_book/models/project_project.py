# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import api, fields, models


class ProjectProject(models.Model):
    _inherit = "project.project"

    construction_book_ids = fields.One2many("construction.book", "project_id")

    def action_open_construction_book(self):
        """The construction book of the site (created the first time, with its documents)."""
        self.ensure_one()
        book = self.construction_book_ids[:1]
        if not book:
            book = self.env["construction.book"].create({"project_id": self.id})
            book.action_collect()
        return {
            "type": "ir.actions.act_window", "res_model": "construction.book", "res_id": book.id,
            "view_mode": "form", "target": "current",
        }

    book_key_template_ids = fields.Many2many(
        "construction.book.key.template", "construction_book_key_template_project_rel", "project_id", "template_id",
        string="Key Templates",
        help="The documents of the site (e.g. the reception reports) and their keys: the values go to the "
             "conversion server.")
    book_key_value_ids = fields.One2many(
        "construction.book.key.value", "project_id", string="Document Keys", domain=[("task_id", "=", False)],
        help="The keys of the documents of the site; the shared ones are inherited by its tasks.")
    book_key_missing_count = fields.Integer(compute="_compute_book_key_missing", string="Keys Missing")

    @api.depends("book_key_value_ids.value", "book_key_template_ids")
    def _compute_book_key_missing(self):
        for project in self:
            project.book_key_missing_count = len(project.book_key_value_ids.filtered(
                lambda line: line.required and line.origin == "missing"))

    @api.model_create_multi
    def create(self, vals_list):
        projects = super().create(vals_list)
        projects.filtered("book_key_template_ids")._sync_book_keys()
        return projects

    def write(self, vals):
        res = super().write(vals)
        if "book_key_template_ids" in vals:
            self._sync_book_keys()
        return res

    def _sync_book_keys(self):
        """One value line per key of the templates of the site (a shared key once, for all the
        templates that include it) and their documents attached to the project, once."""
        Value = self.env["construction.book.key.value"].sudo()
        for project in self:
            keys = project.book_key_template_ids._all_keys()
            # the shared keys the templates of the tasks need stay
            needed = keys | project.task_ids.book_key_template_ids._all_keys().filtered(lambda k: k.level == "project")
            project.book_key_value_ids.filtered(lambda line: line.key_id not in needed and not line.value).unlink()
            known = project.book_key_value_ids.key_id
            Value.create([{"project_id": project.id, "key_id": key.id} for key in keys - known])
            _attach_documents(project, project.book_key_template_ids)

    def _book_key_lines(self, template):
        """The lines of the keys of ``template`` (with the included ones) on the project."""
        self.ensure_one()
        keys = template._all_keys()
        return self.sudo().book_key_value_ids.filtered(lambda line: line.key_id in keys)

    def _book_key_fields(self, template):
        """``{key: value}`` of the document of ``template`` on the site, flattened."""
        return {line.name: line.effective_value or "" for line in self._book_key_lines(template)}

    def _book_key_rows(self, template):
        """``{key: [{column: value}]}`` of the list keys of the document of ``template``."""
        return {line.name: line.key_id._rows(line.effective_value)
                for line in self._book_key_lines(template) if line.key_id.columns}


def _attach_documents(record, templates):
    """The documents of the templates attached to ``record`` (a project or a task), once."""
    Attachment = record.env["ir.attachment"].sudo()
    attached = Attachment.search([("res_model", "=", record._name), ("res_id", "=", record.id),
                                  ("construction_book_origin_id", "!=", False)]).construction_book_origin_id
    for template in templates:
        for document in template.attachment_ids - attached:
            document.copy({
                "res_model": record._name, "res_id": record.id, "res_field": False, "public": False,
                "construction_book_key_template_id": template.id,
                "construction_book_origin_id": document.id,
            })


class ProjectTask(models.Model):
    _inherit = "project.task"

    book_key_template_ids = fields.Many2many(
        "construction.book.key.template", string="Key Templates",
        help="The documents of the task and their keys: the values go to the conversion server.")
    book_key_value_ids = fields.One2many("construction.book.key.value", "task_id", string="Document Keys")
    book_key_missing_count = fields.Integer(compute="_compute_book_key_missing", string="Keys Missing")

    @api.depends("book_key_value_ids.value", "book_key_template_ids")
    def _compute_book_key_missing(self):
        for task in self:
            task.book_key_missing_count = len(task.book_key_value_ids.filtered(
                lambda line: line.required and line.origin == "missing"))

    @api.model_create_multi
    def create(self, vals_list):
        tasks = super().create(vals_list)
        tasks.filtered("book_key_template_ids")._sync_book_keys()
        return tasks

    def write(self, vals):
        res = super().write(vals)
        if "book_key_template_ids" in vals:
            self._sync_book_keys()
        return res

    def _sync_book_keys(self):
        """One value line per key of the templates (the project keys also on the project) and
        the documents of the templates attached to the task, once."""
        Value = self.env["construction.book.key.value"].sudo()
        for task in self:
            keys = task.book_key_template_ids._all_keys()
            lines = task.book_key_value_ids
            lines.filtered(lambda line: line.key_id not in keys and not line.value).sudo().unlink()
            known = {line.key_id.name for line in task.book_key_value_ids}
            new = []
            for key in keys:
                if key.name not in known:
                    known.add(key.name)
                    new.append({"task_id": task.id, "key_id": key.id})
            Value.create(new)
            if task.project_id:
                project = task.project_id
                project_known = set(project.book_key_value_ids.filtered(lambda v: v.level == "project").mapped("name"))
                project_new = []
                for key in keys.filtered(lambda k: k.level == "project"):
                    if key.name not in project_known:
                        project_known.add(key.name)
                        project_new.append({"project_id": project.id, "key_id": key.id})
                Value.create(project_new)
            _attach_documents(task, task.book_key_template_ids)

    def _book_key_fields(self):
        """``{key: value}`` of the documents of the task, flattened: every key of its templates
        (a list also as its text, for a document that prints it in one place)."""
        self.ensure_one()
        return {line.name: line.effective_value or "" for line in self.sudo().book_key_value_ids}

    def _book_key_rows(self):
        """``{key: [{column: value}]}`` of the list keys of the task: the rows of their tables."""
        self.ensure_one()
        return {line.name: line.key_id._rows(line.effective_value)
                for line in self.sudo().book_key_value_ids if line.key_id.columns}
