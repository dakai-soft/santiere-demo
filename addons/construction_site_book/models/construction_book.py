# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from bisect import bisect_left

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain


class ConstructionBook(models.Model):
    """The construction book of a site: the documents the site manager chooses and orders.

    The generation is only started here; the exchange with the conversion server runs in the
    background (``construction.book.generation``) and the people concerned are notified at the
    end."""

    _name = "construction.book"
    _description = "Construction Book"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(compute="_compute_name", store=True)
    project_id = fields.Many2one(
        "project.project", string="Site", required=True, index=True, ondelete="cascade",
        domain=[("is_construction_site", "=", True)])
    company_id = fields.Many2one(related="project_id.company_id", store=True, index=True)
    manager_id = fields.Many2one(related="project_id.user_id", string="Site Manager")
    type_id = fields.Many2one(
        "construction.book.type", string="Book Type", tracking=True,
        default=lambda self: self.env.company.construction_book_type_id,
        help="Chapters, rules and required documents of the book.")
    checklist_ids = fields.One2many("construction.book.checklist", "book_id", string="Required Documents", copy=False)
    missing_count = fields.Integer(compute="_compute_missing", string="Missing Documents")
    line_ids = fields.One2many("construction.book.line", "book_id", string="Documents", copy=False)
    included_count = fields.Integer(compute="_compute_counts", string="Included Documents")
    generation_ids = fields.One2many("construction.book.generation", "book_id", string="Generations",
                                     copy=False, domain=[("kind", "=", "book")])
    last_generation_id = fields.Many2one("construction.book.generation", compute="_compute_last_generation")
    state = fields.Selection(
        [("draft", "To Generate"), ("running", "Generating"), ("done", "Generated"),
         ("outdated", "Changed Since"), ("failed", "Failed")],
        compute="_compute_state", string="Status")
    documents_version = fields.Integer(
        readonly=True, copy=False,
        help="Raised by every change of the documents of the book (choice, order, titles).")

    _project_uniq = models.Constraint("unique(project_id)", "A site has one construction book.")

    @api.depends("project_id.name", "type_id.name")
    def _compute_name(self):
        for book in self:
            book.name = "%s - %s" % (book._kind_name(), book.project_id.name or "")

    def _kind_name(self):
        """What the book is called: the name of its type (e.g. the legal name a localization
        gives it), else the generic one."""
        self.ensure_one()
        return self.type_id.name or _("Construction Book")

    @api.depends("line_ids.included")
    def _compute_counts(self):
        for book in self:
            book.included_count = len(book.line_ids.filtered("included"))

    @api.depends("checklist_ids.state")
    def _compute_missing(self):
        for book in self:
            book.missing_count = len(book.checklist_ids.filtered(lambda c: c.mandatory and c.state == "missing"))

    @api.model_create_multi
    def create(self, vals_list):
        books = super().create(vals_list)
        books._sync_checklist()
        books._sync_chapters()
        return books

    def write(self, vals):
        before = {book.id: book._line_order() for book in self} if "line_ids" in vals else {}
        res = super().write(vals)
        if "type_id" in vals:
            self._sync_checklist()
            self._sync_chapters()
        elif "line_ids" in vals:
            # the site manager moved documents: a dragged document is in the chapter it is listed under
            self._chapters_from_positions(before)
            self._sync_chapters()
        return res

    def _sync_checklist(self):
        """One checklist item per required document of the type."""
        for book in self.sudo():
            wanted = book.type_id.requirement_ids
            book.checklist_ids.filtered(lambda c: c.requirement_id not in wanted).unlink()
            missing = wanted - book.checklist_ids.requirement_id
            self.env["construction.book.checklist"].create([{"book_id": book.id, "requirement_id": r.id} for r in missing])

    @api.depends("generation_ids")
    def _compute_last_generation(self):
        for book in self:
            book.last_generation_id = book.generation_ids.sorted("id")[-1:]

    @api.depends("generation_ids.state", "documents_version")
    def _compute_state(self):
        for book in self:
            generation = book.last_generation_id
            if not generation:
                book.state = "draft"
            elif generation.state in ("done",):
                changed = book.documents_version != generation.documents_version
                book.state = "outdated" if changed else "done"
            elif generation.state in ("failed", "cancelled"):
                book.state = "failed"
            else:
                book.state = "running"

    # ------------------------------------------------------------------
    # Documents
    # ------------------------------------------------------------------
    def _rules(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        rules = self.env["construction.book.rule"].search(
            ["|", ("company_id", "=", False), ("company_id", "=", company.id)])
        return rules.filtered(lambda rule: not rule.type_ids or self.type_id in rule.type_ids)

    def action_collect(self):
        """Add the documents found by the rules that are not in the book yet; the choices and
        the order of the site manager stay."""
        self.check_access("write")
        # the rules read the sources (receptions, tasks...) the site manager may not read
        for book in self.sudo():
            documents = book.line_ids.filtered(lambda line: not line.display_type)
            known = {(line.attachment_id.id, line.task_id.id) for line in documents}
            sequence = max(book.line_ids.mapped("sequence") or [0])
            vals_list = []
            for vals in book._collect_vals():
                key = (vals["attachment_id"], vals.get("task_id") or False)
                if key in known:
                    continue
                known.add(key)
                sequence += 10
                vals_list.append({**vals, "sequence": sequence})
            if vals_list:
                self.env["construction.book.line"].create(vals_list)
        self._sync_chapters()
        return True

    # ------------------------------------------------------------------
    # Chapters as headings of the list
    # ------------------------------------------------------------------
    def _chapters(self):
        """The chapters of the book: the ones of its type, else the ones of every type."""
        self.ensure_one()
        Chapter = self.env["construction.book.chapter"]
        return (self.type_id and Chapter.search([("type_id", "=", self.type_id.id)])) or Chapter.search(
            [("type_id", "=", False)])

    def _sync_chapters(self):
        """One heading per chapter of the book (and per chapter its documents are in), one
        "Without chapter" heading while documents have none; then the order, chapter by chapter."""
        Line = self.env["construction.book.line"].with_context(construction_book_renumber=True)
        for book in self.sudo():
            documents = book.line_ids.filtered(lambda line: not line.display_type)
            chapters = book._chapters() | documents.chapter_id
            sections = book.line_ids.filtered("display_type")
            without = sections.filtered(lambda s: not s.chapter_id)
            obsolete = sections.filtered(lambda s: s.chapter_id and s.chapter_id not in chapters)
            need_without = not all(documents.mapped("chapter_id"))
            obsolete |= without[1:] if need_without else without
            obsolete.unlink()
            sections -= obsolete
            lang = (book.company_id or self.env.company).partner_id.lang or self.env.lang
            vals_list = [{
                "book_id": book.id, "display_type": "line_section", "chapter_id": chapter.id,
                "name": chapter.with_context(lang=lang).name, "included": False,
            } for chapter in chapters - sections.chapter_id]
            if need_without and not without:
                vals_list.append({"book_id": book.id, "display_type": "line_section", "chapter_id": False,
                                  "name": self.with_context(lang=lang).env._("Without chapter"), "included": False})
            Line.create(vals_list)
        self._renumber()

    def _renumber(self):
        """Sequences in the order of the book: the chapters in their order (whatever the drag
        did to a heading), each followed by its documents in the order of the site manager;
        documents without chapter last."""
        for book in self.sudo():
            def key(line):
                chapter = line.chapter_id
                return (not chapter, chapter.sequence, chapter.id, not line.display_type, line.sequence, line.id)
            for index, line in enumerate(book.line_ids.sorted(key), start=1):
                if line.sequence != index * 10:
                    line.with_context(construction_book_renumber=True).sequence = index * 10

    def _line_order(self):
        self.ensure_one()
        return self.line_ids.sorted(lambda line: (line.sequence, line.id)).ids

    def _chapters_from_positions(self, before):
        """Only a dragged document changes chapter: it takes the one of the heading above it.
        A dragged heading moves no document: it goes back to the place of its chapter."""
        for book in self.sudo():
            lines = book.line_ids.sorted(lambda line: (line.sequence, line.id))
            moved = _moved(before.get(book.id, []), lines.ids)
            chapter = None  # before the first heading: the document keeps its chapter
            for line in lines:
                if line.display_type:
                    chapter = line.chapter_id
                elif line.id in moved and chapter is not None and line.chapter_id != chapter:
                    line.chapter_id = chapter

    def _collect_vals(self):
        """Values of the lines the book may have: the attachments found by the rules. Other
        modules add theirs (e.g. the document templates of the tasks)."""
        self.ensure_one()
        vals_list = []
        for rule in self._rules():
            records = rule._source_records(self.project_id)
            if not records:
                continue
            for attachment in rule._attachments(records):
                record = self.env[attachment.res_model].browse(attachment.res_id)
                vals_list.append(self._line_vals(attachment, rule, rule._record_task(record), 0))
        return vals_list

    def _line_vals(self, attachment, rule, task, sequence):
        self.ensure_one()
        allowed = self.env["construction.book.line"]._allowed_extension(attachment.name, self.company_id)
        # a document of a key template goes to the required document it provides, in its chapter
        requirement = attachment.sudo().construction_book_key_template_id.requirement_ids.filtered(
            lambda r: r.type_id == self.type_id)[:1]
        return {
            "book_id": self.id,
            "sequence": sequence,
            "attachment_id": attachment.id,
            "rule_id": rule.id,
            "chapter_id": (requirement.chapter_id or rule.chapter_id).id,
            "requirement_id": (requirement or rule.requirement_id).id,
            "task_id": task.id or False,
            "included": rule.include_default and allowed,
        }

    def _touch(self):
        for book in self.sudo():
            book.documents_version += 1

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------
    def _check_can_generate(self):
        self.ensure_one()
        user = self.env.user
        if user != self.project_id.user_id and not user.has_group("construction_site.group_construction_manager"):
            raise UserError(_("Only the site manager (%s) starts the generation of the construction book.",
                              self.project_id.user_id.name or _("not set")))
        lines = self.line_ids.filtered("included")
        if not lines:
            raise UserError(_("No document is included in the book."))
        refused = lines.filtered(lambda line: not line.allowed)
        if refused:
            raise UserError(_("These documents cannot go into the book (file type): %s",
                              ", ".join(refused.mapped("name"))))
        lines._check_before_generation()
        if self.state == "running":
            raise UserError(_("A generation of this book is already running."))
        self.env["construction.book.server"]._check_configured()

    def action_generate(self):
        """Start the generation: the documents go to the conversion server in the background;
        the requester and the superiors of the site manager are notified at the end."""
        for book in self:
            book._check_can_generate()
            generation = self.env["construction.book.generation"].create({
                "book_id": book.id,
                "requested_by_id": self.env.uid,
                "storage": (book.company_id or self.env.company).construction_book_storage,
                "documents_version": book.documents_version,
            })
            generation._snapshot()
            body = Markup("<p>%s</p>") % _("Generation of the construction book started (%s documents).",
                                          len(generation.item_ids))
            warnings = book.line_ids.filtered("included")._generation_warnings()
            warnings += [_("Required document missing: %(doc)s (%(who)s)", doc=item.requirement_id.display_name,
                           who=item.responsible or "-")
                         for item in book.checklist_ids.filtered(lambda c: c.mandatory and c.state == "missing")]
            if warnings:
                body += Markup("<p>%s</p><ul>%s</ul>") % (
                    _("Warning, left empty in the documents:"),
                    Markup("").join(Markup("<li>%s</li>") % warning for warning in warnings))
            book.message_post(body=body)
        self.env.ref("construction_site_book.ir_cron_construction_book_generation")._trigger()
        return True

    def action_open_result(self):
        self.ensure_one()
        return self.last_generation_id.action_open_result()

    def _notification_partners(self, generation):
        """The requester, the site manager and every superior of the site manager."""
        self.ensure_one()
        partners = generation.requested_by_id.partner_id | self.project_id.user_id.partner_id
        employee = self.project_id.user_id.with_company(self.company_id or self.env.company).employee_id.sudo()
        seen = self.env["hr.employee"]
        while employee and employee not in seen:
            seen |= employee
            employee = employee.parent_id
            partners |= employee.user_id.partner_id
        return partners

    @api.model
    def _search_for_project(self, project):
        return self.search(Domain("project_id", "=", project.id), limit=1)


def _moved(old, new):
    """Ids of ``new`` out of their order in ``old``: all but a longest subsequence kept in order."""
    rank = {line_id: index for index, line_id in enumerate(old)}
    tails, tail_ids, parent = [], [], {}
    for line_id in (line_id for line_id in new if line_id in rank):
        pos = bisect_left(tails, rank[line_id])
        parent[line_id] = tail_ids[pos - 1] if pos else None
        tails[pos:pos + 1] = [rank[line_id]]
        tail_ids[pos:pos + 1] = [line_id]
    stay, line_id = set(), tail_ids[-1] if tail_ids else None
    while line_id is not None:
        stay.add(line_id)
        line_id = parent[line_id]
    return set(new) - stay
