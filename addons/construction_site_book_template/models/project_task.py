# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import models

OPIS_KEYS = ("prefix_document", "cod_document", "data_document")


class ProjectTask(models.Model):
    _inherit = "project.task"

    def _book_opis_parameter(self, template):
        """The OPIS line of the task for the template file ``template``."""
        self.ensure_one()
        return self.opis_parameter_ids.filtered(lambda p: p.document_sablon_id == template)[:1]

    def _book_key_values(self):
        """Values of the keys for the documents of the task: those of the site, overridden by
        the parent tasks, then by the task itself (the closest wins; an empty value never
        overrides)."""
        self.ensure_one()
        chain, task = [], self
        while task and task not in chain:
            chain.insert(0, task)  # the root first, the task last
            task = task.parent_id
        values = {}
        for params in [self.project_id.parameter_ids] + [t.parameter_ids for t in chain]:
            values.update({p.key: p.value for p in params if p.key and p.value})
        return values

    def _book_template_fields(self, template):
        """``{key: value}`` sent with the template ``template``: its keys, then the OPIS ones."""
        self.ensure_one()
        values = self._book_key_values()
        keys = template.document_template_id.parameter_ids.mapped("key")
        result = {key: values.get(key) or "" for key in keys}
        opis = self._book_opis_parameter(template)
        result.update({
            "prefix_document": opis.prefix_document or template.document_template_id.prefix_document or "",
            "cod_document": opis.cod_document or "",
            "data_document": opis.data_document.strftime("%d.%m.%Y") if opis.data_document else "",
        })
        return result
