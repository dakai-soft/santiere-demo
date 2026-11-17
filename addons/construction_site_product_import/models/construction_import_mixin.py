# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Turns a parsed outline into tasks and the resources planned on them.

The reader in :mod:`outline_reader` only shapes the sheet; every decision that
needs the database lives here, behind two extension points:

``_import_sections``
    the resource blocks this database can plan.  Each satellite module adds its
    own entry -- manpower, equipment, subcontracting, transport -- so the base
    module never has to know which of them are installed.

``_import_resolve_*``
    how a name in the file becomes a record.  Names are all the file carries,
    which is the point: the same file can be imported again after the plan has
    been revised, and it updates what is already there instead of needing the
    external ids nobody maintains in Excel.
"""

import logging

from odoo import _, models
from odoo.exceptions import ValidationError


from .xls_reader import fold, like_pattern, read_rows
from .outline_reader import (
    FIRST_FREE_COLUMN,
    build_section_aliases,
    is_outline,
    item_cell,
    parse_outline,
)


_logger = logging.getLogger(__name__)


class ConstructionImportMixin(models.AbstractModel):
    _name = "construction.site.import.mixin"
    _description = "Outline XLS import of tasks and their planned resources"

    # -- what the file may contain -------------------------------------------

    def _import_sections(self):
        """Resource blocks this database can plan, by section key.

        A spec says which one2many of ``project.task`` holds the block, which
        many2one of a line identifies the resource, and which fields the three
        columns of a resource -- quantity, unit cost and planned date -- write
        to.  Any of them may be left out when the line has nothing to write it
        to: subcontracting, for one, plans its dates off the task itself and so
        has no date field of its own.

        A row with an empty name is refused, unless the spec sets
        ``allow_unnamed``: its resolver then decides what an unnamed line is.

        A module adding a column of its own adds its field to the spec the
        same way -- the spec is a plain dict, and every reader of it uses
        ``get``.

        A unit cost has two possible fields because most lines derive theirs
        from the resource -- the product's cost price, the machine's cost per
        hour -- which means a value written into it does not survive the next
        recompute.  ``cost_override_field`` is where a price named by the file
        goes in that case: the compute reads it and prefers it, so the price
        holds, while a line that names none keeps following the resource.
        """
        return {
            "product": {
                "label": _("Products"),
                "field": "task_product_ids",
                "item_field": "product_id",
                "resolver": "_import_resolve_product",
                "qty_field": "planned_qty",
                # Two fields for one column. A project that plans prices per
                # task owns planned_cost_unit from the form, so the price is
                # written there directly; everywhere else that field is derived
                # from the product's cost price, and a written value would be
                # recomputed away -- so the price is also recorded in
                # unit_cost_override, which the compute reads. One of the two
                # always lands, and material_planned_cost follows from it.
                "cost_field": "planned_cost_unit",
                "cost_override_field": "unit_cost_override",
                "date_field": "planned_date",
                "flag_field": "product_ok",
            },
        }

    def _import_section_aliases(self):
        """Spreadsheet keyword -> section key, for the sections we can handle."""
        return build_section_aliases(self._import_sections().keys())

    def _import_creates_products(self):
        """Whether a resource named in the file may be created when missing.

        Never.  The plan is written against a maintained catalogue: the only
        records this import creates are the tasks and sub-tasks, because those
        *are* the structure of the plan.  A product, an employee, a machine or a
        vehicle the file names but the database does not have is a typo or a
        piece of missing master data, and either way the planner has to see it
        rather than find an invented record later.
        """
        return False

    # -- reading -------------------------------------------------------------

    def _import_is_outline(self, data):
        """Whether the uploaded workbook ``data`` is an outline."""
        return is_outline(read_rows(data))

    def _import_read_outline(self, data):
        """``(tasks, sections)`` read out of the uploaded workbook ``data``."""
        return parse_outline(read_rows(data), self._import_section_aliases())

    # -- writing -------------------------------------------------------------

    def _import_outline(self, data, project, task=None):
        """Import the workbook ``data`` as an outline."""
        return self._import_outline_rows(read_rows(data), project, task)

    def _import_outline_rows(self, rows, project, task=None):
        """Import the outline in ``rows`` under ``project`` and, if given, ``task``.

        Returns the counters of what was created and updated, for the message
        shown once the import is over.
        """
        if not project:
            raise ValidationError(_("This record is not linked to a project."))
        tasks, sections = parse_outline(rows, self._import_section_aliases())
        specs = self._import_sections()
        if sections and not task:
            first = sections[0]
            raise ValidationError(
                _(
                    "Row %(row)s: the file opens with a '%(section)s' block "
                    "before naming any task.\n\nImporting on a project needs "
                    "the task in column A; only an import on a single task can "
                    "plan resources straight away.",
                    row=first["row"],
                    section=specs.get(first["key"], {}).get("label", first["key"]),
                )
            )
        counters = dict.fromkeys(
            ("tasks_created", "tasks_matched", "lines_created",
             "lines_updated", "dates_ignored"), 0
        )
        planned = {}
        for section in sections:
            self._import_collect(task, section, specs, planned, counters)
        self._import_walk(tasks, project, task, specs, planned, counters)
        self._import_flush(planned, specs, counters)
        return counters

    def _import_walk(self, nodes, project, parent, specs, planned, counters):
        for node in nodes:
            task = self._import_task(node, project, parent, counters)
            for section in node["sections"]:
                self._import_collect(task, section, specs, planned, counters)
            self._import_walk(
                node["children"], project, task, specs, planned, counters
            )

    def _import_task(self, node, project, parent, counters):
        """The task ``node`` names, created under ``parent`` when it is new."""
        task = self._import_match(
            "project.task", ("name", "reference"), node["name"],
            row=node["row"],
            domain=[
                ("project_id", "=", project.id),
                ("parent_id", "=", parent.id if parent else False),
            ],
        )
        if task:
            counters["tasks_matched"] += 1
            if node.get("deadline") and task.date_deadline != node["deadline"]:
                # Written on a task that already existed too, or a revised
                # deadline would only ever reach the tasks the file creates.
                task.date_deadline = node["deadline"]
            return task
        counters["tasks_created"] += 1
        return self.env["project.task"].create(
            self._import_task_vals(node, project, parent)
        )

    def _import_task_vals(self, node, project, parent):
        partner = (parent.partner_id if parent else False) or project.partner_id
        values = {
            "name": node["name"],
            "project_id": project.id,
            "parent_id": parent.id if parent else False,
            "partner_id": partner.id,
            "sale_line_id": parent.sale_line_id.id if parent else False,
        }
        if node.get("deadline"):
            values["date_deadline"] = node["deadline"]
        return values

    def _import_collect(self, task, section, specs, planned, counters):
        """Add one block of the file to what is going to be written.

        Rows that land on the same key are the same plan, so their quantities
        are summed -- and re-importing that file plans the same total rather
        than doubling it, because the sum replaces what is stored.  What the
        key is made of is ``_import_entry_key``'s business, so a module that
        reads a column of its own can make that column part of the identity.
        """
        spec = specs.get(section["key"])
        if not spec:
            raise ValidationError(
                _(
                    "Row %(row)s: this database cannot import a '%(section)s' "
                    "block -- the module that plans it is not installed.",
                    row=section["row"],
                    section=section["key"],
                )
            )
        if not task:
            raise ValidationError(
                _(
                    "Row %(row)s: a '%(section)s' block has no task above it.",
                    row=section["row"],
                    section=spec["label"],
                )
            )
        for item in section["items"]:
            if not item["name"] and not spec.get("allow_unnamed"):
                raise ValidationError(
                    _(
                        "Row %(row)s: a '%(section)s' line needs a name.",
                        row=item["row"],
                        section=spec["label"],
                    )
                )
            # An empty recordset is a valid answer -- a line planned with no
            # resource of its own (a block with ``allow_unnamed``); only None
            # skips the row.
            record = getattr(self, spec["resolver"])(item, spec, counters)
            if record is None:
                continue
            key = self._import_entry_key(task, section, record, item)
            entry = planned.get(key)
            if entry is None:
                entry = self._import_entry(task, section, record, item)
                planned[key] = entry
            self._import_accumulate(entry, item)

    # -- the three hooks a column of one's own hangs off ---------------------

    def _import_free_column(self):
        """The first column of a resource this import does not read itself.

        A module adding a column of its own counts from here rather than from
        the left margin, so that if the base ever reads one more, the offsets
        move with it instead of quietly landing on the wrong cell.
        """
        return FIRST_FREE_COLUMN

    def _import_item_cell(self, item, column):
        """The cell ``column`` columns right of the resource's name, verbatim.

        Verbatim, not trimmed: a column that tells two plans of one resource
        apart has to keep "radier" and "radier " different, and the file is the
        only place that difference can be written.

        Here rather than only as a function of ``outline_reader`` so a module
        reading a column of its own needs nothing but the mixin -- no import of
        another addon's file, which would take the server down at start-up if
        that file ever moved.
        """
        return item_cell(item, column)


    def _import_entry_key(self, task, section, record, item):
        """What makes two rows of the file the same planned line.

        Keyed on ids, not on the recordsets themselves: the same product
        reached by an exact match on one row and by a folded match on the next
        has to land in the same entry, and that must not depend on how two
        equal recordsets happen to hash.

        The planned date is part of it: the same material delivered twice is
        two expense items, not one delivery of twice the quantity, and a plan
        that merged them would lose the second date on the way in.

        A module that reads a column of its own appends it here when that
        column tells two plans apart -- and then also narrows
        ``_import_line_filters``, or the second plan would keep finding the
        first one's line in the database.
        """
        return (task.id, section["key"], record.id, item["date"])

    def _import_entry(self, task, section, record, item):
        """A fresh accumulator for one planned line.

        Everything the writing side needs is in here, so a module that reads a
        column of its own adds it to this dict rather than reaching back into
        the file later.
        """
        return {
            "task": task,
            "record": record,
            "section": section["key"],
            "qty": 0.0,
            "cost": 0.0,
            "has_cost": False,
            "date": item["date"],
            "has_date": item["has_date"],
            "row": item["row"],
        }

    def _import_accumulate(self, entry, item):
        """Fold one more row of the file into the entry it belongs to.

        Only the quantity adds up -- it is a quantity.  Everything else is a
        property of the plan, so the last row that names one wins.  Whatever
        is part of ``_import_entry_key`` never gets here with two different
        values in the first place, the date included.
        """
        entry["qty"] += item["qty"]
        if item["has_cost"]:
            entry["cost"] = item["cost"]
            entry["has_cost"] = True

    def _import_flush(self, planned, specs, counters):
        """Write every collected resource, updating the line that already exists."""
        filled = {}
        taken = set()
        # Iterated by value, never by key: the key's shape belongs to
        # _import_entry_key, and a module that adds to it must not have to
        # come and change the unpacking here as well.
        for entry in planned.values():
            task, record = entry["task"], entry["record"]
            key = entry["section"]
            spec = specs[key]
            item_field = self._import_item_field(spec, record)
            values = self._import_line_vals(spec, entry, task, counters)
            line = self._import_existing_line(spec, entry, task, record, taken)
            if line:
                taken.add((line._name, line.id))
                line.write(values)
                counters["lines_updated"] += 1
            else:
                values[item_field] = record.id
                values["task_id"] = task.id
                # No context: the line is created with every field it needs
                # spelled out, and a default_task_id here leaked into the
                # analytic line that project.task.equipment and its two
                # siblings create on their own, turning it into a timesheet.
                created = self.env[
                    self._import_line_model(task, spec)
                ].create(values)
                # Claimed straight away: a later row of the same resource that
                # narrows on nothing would otherwise find this line -- the one
                # it has just created -- and revise it instead of planning its
                # own.
                taken.add((created._name, created.id))
                counters["lines_created"] += 1
            filled.setdefault(task, set()).add(key)
        for task, keys in filled.items():
            self._import_reveal(task, *keys)

    def _import_existing_line(self, spec, entry, task, record, taken):
        """The line this entry revises, or an empty set when it is a new plan.

        ``taken`` holds the lines already revised -- and the ones already
        created -- in this run, so two rows can never both land on one line:
        the second falls through and becomes a line of its own, which is what
        the file asked for.

        Keyed on ``(model, id)``: every block keeps its lines in a model of
        its own, each numbered from 1, so an id alone would let a manpower
        line claim the subcontracting line that shares its number.
        """
        item_field = self._import_item_field(spec, record)
        lines = task[spec["field"]].filtered(
            lambda one, field=item_field, item=record: one[field] == item
        )
        for predicate in self._import_line_filters(spec, entry):
            lines = lines.filtered(predicate)
        for line in lines:
            if (line._name, line.id) not in taken:
                return line
        return task[spec["field"]].browse()

    def _import_line_filters(self, spec, entry):
        """Predicates narrowing the stored lines down to the one being revised.

        The resource is matched by the caller; these are what tells two plans
        of the same resource apart.  A module that made a column of its own
        part of ``_import_entry_key`` adds the matching predicate here.

        Each one applies only when the file named the thing it matches on.  An
        empty column is not "the line with nothing there": it is the file
        saying nothing about that column, and it has to keep finding the line
        it planned before the column existed.

        A predicate belongs here only for something that is also in
        ``_import_entry_key`` -- the two have to agree, or a row would be
        merged in memory and then fail to find its line in the database.
        """
        filters = []
        date_field = spec.get("date_field")
        if entry["has_date"] and date_field:
            filters.append(
                lambda one, field=date_field, day=entry["date"]: one[field] == day
            )
        return filters

    def _import_reveal(self, tasks, *keys):
        """Show the blocks of ``keys`` on the form of ``tasks``.

        Each block is behind a tick of its own -- ``product_ok``,
        ``employee_ok`` and so on -- and a block that is not ticked is not drawn
        at all.  Importing into an unticked block would therefore look like it
        had done nothing, which is the one outcome the planner cannot debug.

        Only ever ticked, never cleared: the file says what is planned, not what
        should be hidden.
        """
        specs = self._import_sections()
        values = {}
        for key in keys:
            field = specs.get(key, {}).get("flag_field")
            if field:
                values[field] = True
        if values and tasks:
            tasks.write(values)

    def _import_line_model(self, task, spec):
        return task._fields[spec["field"]].comodel_name

    def _import_item_field(self, spec, record):
        """Which many2one of the line holds ``record``.

        A block usually plans one kind of record, but manpower can be planned
        either on a named employee or on a whole trade, and those are two
        different fields of the same line.
        """
        return spec.get("item_fields", {}).get(record._name, spec["item_field"])

    def _import_line_vals(self, spec, entry, task, counters):
        """Fields to write on a resource line out of one collected entry.

        An empty cost cell, or a zero, is not a price of nothing: it says the
        file names no price, and the line goes back to the one the system
        derives from the resource itself.  So the override is written either
        way -- the price when there is one, zero when there is not, which is
        what hands the line back.  A price that *is* named also goes into the
        field the form shows, so it holds whichever of the two the line reads.

        Blanking that field is what is *not* done: on a project that plans
        prices per task the form owns it, and a file that stops naming a price
        is not asking for the typed one to be wiped.

        The date column is the same story in miniature: a block whose line has
        nowhere to put a date -- subcontracting takes its dates from the task --
        drops it, and counts it, so the planner is told rather than left
        wondering.
        """
        values = {}
        if spec.get("qty_field"):
            values[spec["qty_field"]] = entry["qty"]
        if entry["has_date"]:
            if spec.get("date_field"):
                values[spec["date_field"]] = entry["date"]
            else:
                _logger.info(
                    "Ignoring the date planned on row %s: a %s line is dated "
                    "by its task.", entry["row"], spec["label"],
                )
                counters["dates_ignored"] += 1
        if spec.get("cost_override_field"):
            values[spec["cost_override_field"]] = (
                entry["cost"] if entry["has_cost"] else 0.0
            )
        if entry["has_cost"] and spec.get("cost_field"):
            values[spec["cost_field"]] = entry["cost"]
        return values

    # -- resolving names -----------------------------------------------------

    def _import_or_domain(self, fields, operator, value):
        """``fields`` compared to ``value``, any of them matching."""
        return ["|"] * (len(fields) - 1) + [
            (field, operator, value) for field in fields
        ]

    def _import_match(self, model, fields, name, domain=None, active_test=True,
                      row=None):
        """The record of ``model`` that ``name`` identifies, or an empty set.

        Exact first: that is the indexed case, and the one that must never be
        second-guessed.  Then case and diacritics, which Postgres folds for
        neither ``=`` nor ``ilike``.

        The second pass uses ``=ilike``, not ``ilike``: the pattern has to cover
        the whole value, so "caramida" finds "Cărămidă" but never "Caramida
        rosie".  Two records that fold to the same string are a genuine
        ambiguity and are refused rather than resolved by whichever came first.
        """
        records = self.env[model]
        if not active_test:
            records = records.with_context(active_test=False)
        if not fold(name):
            # An empty name names nothing: Odoo reads ``field = ''`` as "not
            # set" and would match the first record without that field.
            return records
        base = list(domain or [])
        exact = records.search(
            base + self._import_or_domain(fields, "=", name), limit=1
        )
        if exact:
            return exact
        wanted = fold(name)
        if not wanted:
            return records
        candidates = records.search(
            base + self._import_or_domain(fields, "=ilike", like_pattern(name)),
            # The pattern is loose by design -- a wildcard per accented letter --
            # so the net is cast wide and the fold comparison decides.
            limit=100,
        )
        matches = [
            candidate for candidate in candidates
            if any(fold(candidate[field]) == wanted for field in fields)
        ]
        if len(matches) > 1:
            raise ValidationError(
                _(
                    "Row %(row)s: '%(name)s' fits more than one record: "
                    "%(found)s.\n\nWrite the internal reference, or the name "
                    "exactly as it is spelled -- guessing between them would "
                    "plan against the wrong one.",
                    row=row if row is not None else "?",
                    name=name,
                    found=", ".join(
                        repr(match.display_name) for match in matches[:5]
                    ),
                )
            )
        return matches[0] if matches else records

    def _import_resolve_product(self, item, spec=None, counters=None):
        product = self._import_find_product(item["name"], item["row"])
        if product:
            return product
        self._import_check_archived(item)
        raise ValidationError(
            _(
                "Row %(row)s: product '%(product)s' is not in the "
                "catalogue.\n\nAdd it to the catalogue first, or write its "
                "internal reference. The import never creates products.",
                row=item["row"], product=item["name"],
            )
        )

    def _import_find_product(self, name, row=None):
        """The catalogue product ``name`` refers to, if there is one.

        Three ways in: the internal reference or the name, then the mappings
        confirmed on earlier imports -- names typed by a customer or a designer
        rarely match the catalogue -- and each of those two steps also tries the
        name without regard for case or diacritics.
        """
        product = self._import_match(
            "product.product", ("default_code", "name"), name, row=row
        )
        if product:
            return product
        mapping = self._import_match(
            "construction.product.mapper", ("name",), name, row=row
        )
        return mapping.product_id

    def _import_check_archived(self, item):
        """Say so when a name is missing only because it was archived.

        Otherwise the message would send the planner looking for a product that
        is in the catalogue after all, just not active.
        """
        archived = self._import_match(
            "product.product", ("default_code", "name"), item["name"],
            active_test=False, row=item["row"],
        )
        if archived:
            raise ValidationError(
                _(
                    "Row %(row)s: '%(name)s' is in the catalogue but "
                    "archived.\n\nRestore it, or write the name of an active "
                    "product.",
                    row=item["row"], name=item["name"],
                )
            )

    def _import_count(self, counters, key):
        """Bump ``key``, for the callers that keep counters."""
        if counters is not None:
            counters[key] = counters.get(key, 0) + 1

    # -- feedback ------------------------------------------------------------

    def _import_notification(self, counters):
        lines = [
            _(
                "Tasks: %(created)s created, %(matched)s already there.",
                created=counters["tasks_created"],
                matched=counters["tasks_matched"],
            ),
            _(
                "Planned lines: %(created)s created, %(updated)s updated.",
                created=counters["lines_created"],
                updated=counters["lines_updated"],
            ),
        ]
        if counters.get("dates_ignored"):
            # Said out loud rather than logged only: a planner who filled the
            # date column would otherwise not know it was not kept.
            lines.append(
                _(
                    "Planned dates ignored: %s. Subcontracting is dated by the "
                    "task it is planned on, so it has no date of its own.",
                    counters["dates_ignored"],
                )
            )
        message = "\n".join(str(line) for line in lines)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Import done"),
                "message": message,
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
