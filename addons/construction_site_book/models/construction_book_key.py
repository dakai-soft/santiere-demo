# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

SOURCE_ROOTS = ("project", "task", "company")


class ConstructionBookKeyTemplate(models.Model):
    """A set of keys the documents of a task need, with the documents (DOCX templates) that
    use them; a localization brings the ones of its law."""

    _name = "construction.book.key.template"
    _description = "Construction Book Key Template"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    type_id = fields.Many2one("construction.book.type", string="Book Type", index=True,
                              help="Empty: for every type of book.")
    requirement_ids = fields.Many2many(
        "construction.book.requirement", "construction_book_key_template_requirement_rel",
        "template_id", "requirement_id", string="Required Documents",
        help="The required documents of the book these keys and documents provide.")
    key_ids = fields.One2many("construction.book.key", "template_id", string="Keys", copy=True)
    include_ids = fields.Many2many(
        "construction.book.key.template", "construction_book_key_template_include_rel", "template_id", "include_id",
        string="Includes", help="Templates whose keys these documents also use (e.g. the common data of the site).")
    attachment_ids = fields.Many2many(
        "ir.attachment", "construction_book_key_template_attachment_rel", "template_id", "attachment_id",
        string="Documents", help="The documents (DOCX with {{keys}}) attached to the task with these keys.")
    description = fields.Text(translate=True)

    def _all_keys(self):
        """The keys of the templates and of the ones they include."""
        keys, seen, todo = self.env["construction.book.key"], set(), self
        while todo:
            seen.update(todo.ids)
            keys |= todo.key_ids
            todo = todo.include_ids.filtered(lambda t: t.id not in seen)
        return keys


class ConstructionBookKey(models.Model):
    """A key of the documents: where its value is filled and where it comes from by default."""

    _name = "construction.book.key"
    _description = "Construction Book Key"
    _order = "sequence, id"

    template_id = fields.Many2one("construction.book.key.template", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string="Key", required=True, help="As it is written in the documents: {{key}}.")
    label = fields.Char(required=True, translate=True)
    level = fields.Selection(
        [("project", "Project (shared)"), ("task", "Document")], required=True, default="task",
        help="Project (shared): filled once on the project, used by every document of the site. "
             "Document: filled for the document of the template (on the project or the task it is applied to).")
    source = fields.Char(
        help="Default value read from the records, e.g. project.partner_id.name, task.date_deadline, "
             "company.vat. A value typed on the task or the project overrides it.")
    required = fields.Boolean(help="A document without its value is reported before the generation.")
    help = fields.Char(translate=True)
    columns = fields.Char(
        help="A list (a table in the document): the names of its columns, separated by commas, e.g. "
             "name,authority. The value has one row per line, the columns separated by |; the document "
             "repeats the table row that holds {{key.column}}.")

    def _rows(self, value):
        """The rows of a list key: ``[{column: value}]``."""
        self.ensure_one()
        columns = [c.strip() for c in (self.columns or "").split(",") if c.strip()]
        rows = []
        for text in (value or "").splitlines():
            if not text.strip():
                continue
            cells = [cell.strip() for cell in text.split("|")]
            rows.append({column: cells[i] if i < len(cells) else "" for i, column in enumerate(columns)})
        return rows

    _name_template_uniq = models.Constraint("unique(template_id, name)", "A key appears once per template.")

    @api.constrains("source")
    def _check_source(self):
        for key in self.filtered("source"):
            root, _sep, path = key.source.partition(".")
            if root not in SOURCE_ROOTS or not path:
                raise ValidationError(_("The source of %(key)s must start with %(roots)s, e.g. project.partner_id.name.",
                                        key=key.name, roots=", ".join(SOURCE_ROOTS)))

    @api.model
    def _read_source(self, source, task=None, project=None):
        """The value of ``source`` for the task (or the project), as text; '' when the path
        does not exist or is empty."""
        root, _sep, path = (source or "").partition(".")
        project = project or (task and task.project_id)
        record = {"project": project, "task": task,
                  "company": (project and project.company_id) or self.env.company}.get(root)
        if not record or not path:
            return ""
        for name in path.split("."):
            if name not in record._fields:
                return ""
            value = record[name]
            if isinstance(value, models.BaseModel):
                record = value
                continue
            return self._format(record._fields[name], value)
        return ", ".join(record.mapped("display_name"))

    @api.model
    def _format(self, field, value):
        if value in (False, None):
            return ""
        if field.type == "date":
            return value.strftime("%d.%m.%Y")
        if field.type == "datetime":
            return fields.Datetime.context_timestamp(self, value).strftime("%d.%m.%Y")
        if field.type == "boolean":
            return _("Yes") if value else _("No")
        if field.type == "selection":
            return dict(field._description_selection(self.env)).get(value, value)
        return str(value)


class ConstructionBookKeyValue(models.Model):
    """The value of a key on a task or on the project: typed, or read from the records. On the
    project a line per key record: the documents of two templates keep their own values."""

    _name = "construction.book.key.value"
    _description = "Construction Book Key Value"
    _order = "level desc, sequence, id"

    project_id = fields.Many2one("project.project", index=True, ondelete="cascade")
    task_id = fields.Many2one("project.task", index=True, ondelete="cascade")
    key_id = fields.Many2one("construction.book.key", required=True, ondelete="cascade")
    template_id = fields.Many2one(related="key_id.template_id", string="Template")
    name = fields.Char(related="key_id.name", string="Key")
    label = fields.Char(related="key_id.label")
    level = fields.Selection(related="key_id.level", store=True)
    sequence = fields.Integer(related="key_id.sequence", store=True)
    required = fields.Boolean(related="key_id.required")
    columns = fields.Char(related="key_id.columns")
    value = fields.Text(help="Typed here: overrides the value inherited or read from the records.")
    effective_value = fields.Char(string="Value Used", compute="_compute_effective")
    origin = fields.Selection(
        [("own", "Here"), ("parent", "Parent Task"), ("project", "Project"), ("source", "Records"),
         ("missing", "Missing")], compute="_compute_effective", string="From")

    _task_key_uniq = models.UniqueIndex("(task_id, key_id) WHERE task_id IS NOT NULL",
                                        "A key appears once per task.")
    _project_key_uniq = models.UniqueIndex("(project_id, key_id) WHERE task_id IS NULL",
                                           "A key appears once per project.")

    @api.depends("value", "key_id.source", "task_id.parent_id.book_key_value_ids.value",
                 "task_id.project_id.book_key_value_ids.value", "project_id")
    def _compute_effective(self):
        for line in self:
            line.effective_value, line.origin = line._resolve()

    def _resolve(self):
        """(value, origin): typed here, else on a parent task, else on the project, else read
        from the records; the closest wins and an empty value never overrides."""
        self.ensure_one()
        if self.value:
            return self.value, "own"
        task, key = self.task_id, self.key_id
        if task:
            parent, seen = task.parent_id, set()
            while parent and parent.id not in seen:
                seen.add(parent.id)
                found = parent.book_key_value_ids.filtered(lambda v: v.name == key.name and v.value)[:1]
                if found:
                    return found.value, "parent"
                parent = parent.parent_id
            project_line = task.project_id.book_key_value_ids.filtered(
                lambda v: v.name == key.name and v.value and v.level == "project")[:1]
            if project_line:
                return project_line.value, "project"
        value = key._read_source(key.source, task=task or None, project=self.project_id or task.project_id)
        return (value, "source") if value else ("", "missing")
