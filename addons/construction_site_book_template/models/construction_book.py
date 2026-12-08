# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
import os

from odoo import models


class ConstructionBook(models.Model):
    _inherit = "construction.book"

    def _collect_vals(self):
        """Plus the document templates chosen on the tasks (the OPIS lines of the task): the
        template itself goes to the server, with the values of its keys."""
        vals_list = super()._collect_vals()
        chapter = self.env.ref("construction_site_book.chapter_execution", raise_if_not_found=False)
        Line = self.env["construction.book.line"]
        for task in self.project_id.with_context(active_test=False).task_ids:
            for opis in task.opis_parameter_ids.filtered("document_sablon_id"):
                template = opis.document_sablon_id
                allowed = Line._allowed_extension(template.name, self.company_id)
                vals_list.append({
                    "book_id": self.id,
                    "attachment_id": template.id,
                    "task_id": task.id,
                    "chapter_id": chapter.id if chapter else False,
                    "name": opis.denumire_document_opis or os.path.splitext(opis.name or template.name or "")[0],
                    "code": opis.cod_document,
                    "date": opis.data_document,
                    "included": allowed,
                })
        return vals_list
