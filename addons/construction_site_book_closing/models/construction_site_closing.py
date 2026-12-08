# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from odoo import _, models


class ConstructionSiteClosing(models.Model):
    """Closing a site needs its construction book generated, with the documents as they are."""

    _inherit = "construction.site.closing"

    def _run_checks(self):
        return super()._run_checks() + self._check_suite_book()

    def _check_suite_book(self):
        book = self.project_id.sudo().construction_book_ids[:1]
        messages = {
            "draft": _("The construction book was never generated: the site manager chooses and "
                       "orders its documents, then generates it."),
            "running": _("The construction book is being generated: wait for the notification."),
            "outdated": _("The documents of the construction book changed after its last generation: "
                          "generate it again."),
            "failed": _("The last generation of the construction book failed: %s",
                        book.last_generation_id.error or ""),
        }
        if not book:
            state, message = "draft", messages["draft"]
        elif book.state == "done":
            generation = book.last_generation_id
            state, message = "done", _("The construction book is generated: %(pages)s pages, %(count)s documents.",
                                       pages=generation.pages,
                                       count=len(generation.item_ids.filtered(lambda i: i.status != "failed")))
        else:
            state, message = book.state, messages[book.state]
        checks = [self._check_vals(
            "construction_book", "documentation", _("Construction book"), book.sudo(False),
            state != "done", message, records_name=_("Construction Book"),
        )]
        if book.type_id:
            # with warranty: the reception at completion; definitive: the final reception too
            stages = {"completion"} if self.closing_type == "warranty" else {"completion", "final"}
            missing = book.checklist_ids.filtered(lambda c: c.mandatory and c.state == "missing" and c.stage in stages)
            checks.append(self._check_vals(
                "construction_book_required", "documentation", _("Required documents of the book"), book.sudo(False),
                bool(missing),
                _("Missing: %s", "; ".join(f"{c.requirement_id.display_name} ({c.responsible or '-'})" for c in missing))
                if missing else _("Every required document of the %s is in the book.", book.type_id.name),
                records_name=_("Construction Book"),
            ))
        if book:
            # the documents of the law (reception reports, data sheet) are filled in: their keys have values
            lines = book.line_ids.filtered(lambda l: l.included and l.sudo().attachment_id.construction_book_key_template_id)
            missing = [(line, line._missing_keys()) for line in lines]
            missing = [(line, keys) for line, keys in missing if keys]
            checks.append(self._check_vals(
                "construction_book_keys", "documentation", _("Documents of the book filled in"), book.sudo(False),
                bool(missing),
                "; ".join(f"{line.name}: {', '.join(keys)}" for line, keys in missing) if missing
                else _("%s documents of the book have every required key filled in.", len(lines)),
                records_name=_("Construction Book"),
            ))
        return checks
