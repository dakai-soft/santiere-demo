# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Reader for the one-sheet outline template of a construction site plan.

The flat template read by :mod:`xls_reader` puts one product per row and
repeats the task on every one of them.  It cannot describe a sub-task, and it
carries one column per resource kind, so planning manpower next to materials
means widening every file that was ever produced.

This reader takes the opposite shape: the sheet is read as an outline, where
the column a row starts in *is* its depth.  A cell holding a section keyword
(``Produse``, ``Angajati``, ``Utilaje``, ``Subcontractari``, ``Transport``)
opens a block of resources for the task it sits under; anything else is a task
name, and a task written one column further right than the task above it is a
sub-task of it::

    A            B            C               D      E      F
    Fundatie
                 produse      Beton C25/30    120    310    2026-03-01
                              Fier beton      4500   5.2
                 angajati     Zidar           80     26     2026-03-04
    Structura
                 Cofraje                                    <- sub-task
                              produse         Panel   40     95

A resource is four columns: its name, the quantity planned, the unit cost
planned and the date it is planned for.  The last two may be left empty -- or,
for the cost, set to zero -- and then the line keeps what it already has: the
price the system derives from the resource itself, and the date the plan gives
it.  A task is a name, optionally followed by a date, which is its deadline::

    Fundatie     2026-06-30                     <- task with a deadline
    Fundatie     Cofraje                         <- task and its sub-task
    Fundatie     2026-06-30   Cofraje            <- both

Nothing but the outline decides the hierarchy, which is what lets the file be
re-imported: tasks and resource lines are matched back by name, so no external
id ever has to appear in it.

Everything here is plain data handling -- resolving a name to a record and
writing the lines is the job of ``construction.site.import.mixin``.
"""

from odoo import _
from odoo.exceptions import ValidationError

from .xls_reader import (
    as_text,
    column_letter,
    is_blank,
    looks_like_date,
    normalize_label,
    to_date,
    to_float,
)

# Section keyword -> key of the resource block it opens.  Only the keys a
# database actually has a handler for are accepted; a file asking for a block
# whose module is not installed is reported instead of being skipped.
KNOWN_SECTIONS = {
    "produse": "product",
    "produs": "product",
    "materiale": "product",
    "material": "product",
    "products": "product",
    "materials": "product",
    "angajati": "employee",
    "angajat": "employee",
    "manopera": "employee",
    "personal": "employee",
    "employees": "employee",
    "labour": "employee",
    "labor": "employee",
    "utilaje": "equipment",
    "utilaj": "equipment",
    "echipamente": "equipment",
    "echipament": "equipment",
    "equipment": "equipment",
    "subcontractari": "subcontracting",
    "subcontractare": "subcontracting",
    "subcontractanti": "subcontracting",
    "subantreprenori": "subcontracting",
    "subcontracting": "subcontracting",
    "transport": "transport",
    "transporturi": "transport",
    "transports": "transport",
}

# Words that mark a row as a task even when the name beside them could be read
# as something else -- the escape hatch for a task that happens to be called
# "Produse".
TASK_KEYWORDS = ("task", "tasks", "subtask", "sub task", "sarcina", "sarcini",
                 "subsarcina", "sub sarcina", "activitate", "activitati")

# Cells that only label the columns of the template.  A row made of nothing but
# these is the legend of the file, not data.
LEGEND_LABELS = ("nume", "denumire", "name", "cantitate", "cant", "qty", 
                 "quantity", "ore", "nr ore", "numar ore", "hours", "km",
                 "cost", "cost unitar", "pret", "pret unitar", "cost ora",
                 "unit cost", "planned cost", "cost planificat", "data",
                 "data planificata", "planned date", "date", "descriere",
                 "description", "observatii", "remarks", "pd")


def build_section_aliases(available_keys):
    """Keyword -> section key, restricted to the sections that have a handler."""
    return {
        alias: key
        for alias, key in KNOWN_SECTIONS.items()
        if key in available_keys
    }


def is_outline(rows):
    """Whether ``rows`` are an outline rather than the flat product template.

    The same field takes both files, so the shape has to be recognised from the
    content.  Three things give an outline away, and none of them can happen in
    a flat file, where column A always holds the product name and column C the
    quantity:

    * a row that starts past column A -- an indented block;
    * a section keyword alone in column A, past the header row;
    * a section keyword past column A followed by a *name* rather than by a
      number, which is the one-row-per-line form.  In a flat file the cell after
      the task is the quantity, so a task that happens to be called "Materiale"
      is not mistaken for a block.
    """
    for offset, line in enumerate(rows or []):
        if is_blank(line):
            continue
        cells = _cells(line)
        if not cells:
            continue
        index, value = cells[0]
        if index > 0:
            return True
        if offset and len(cells) == 1 and normalize_label(value) in KNOWN_SECTIONS:
            return True
        if _has_inline_section(line, cells):
            return True
    return False


def _has_inline_section(line, cells):
    """Whether a row plans a block on the same line as its task."""
    for index, value in cells[1:]:
        if normalize_label(value) not in KNOWN_SECTIONS:
            continue
        following = _at(line, index + 1)
        if following != "" and not isinstance(following, (int, float)):
            return True
    return False


def parse_outline(rows, aliases, first_row=1):
    """Read ``rows`` as an outline.

    Returns a ``(tasks, sections)`` tuple: the top level tasks, each with its
    own ``children`` and ``sections``, and the sections that appeared before any
    task -- which belong to whatever record the file is imported on.
    """
    state = _Outline(aliases)
    for offset, line in enumerate(rows or []):
        # We assume first row is a header
        if offset == 0:
            continue
        if is_blank(line):
            continue
        state.consume(line, offset + first_row)
    if not state.tasks and not state.sections:
        raise ValidationError(
            _(
                "Nothing to import: the file holds no task and no resource "
                "block.\n\nA task goes in column A, and the block it plans "
                "(Produse, Angajati, Utilaje, Subcontractari, Transport) one "
                "column further right."
            )
        )
    return state.tasks, state.sections


class _Outline:
    """The outline being built, plus where in it the next row belongs."""

    def __init__(self, aliases):
        self.aliases = aliases or {}
        self.tasks = []       # top level task nodes, in file order
        self.sections = []    # sections that opened before any task
        self._open_tasks = []  # ancestors of the current row, shallowest first
        self._section = None   # the block rows are currently being added to

    def consume(self, line, row_number):
        """Read one row, left to right, into the outline."""
        cells = _cells(line)
        if not cells or self._is_legend(cells):
            return
        index = 0
        while index < len(cells):
            column, value = cells[index]
            label = normalize_label(value)
            if label in self.aliases:
                self._open_section(self.aliases[label], column, row_number)
                if _next_filled(line, column + 1) is not None:
                    self._add_item(_read_item(line, column + 1, row_number))
                return
            if index == 0 and self._section and column > self._section["depth"]:
                # Read from the block's name column, not from the first filled
                # cell: a row may leave the name empty (manpower planned on an
                # internal product only), and its quantity must not be taken
                # for the name.
                self._add_item(_read_item(
                    line, self._section["depth"] + 1, row_number
                ))
                return
            if label in KNOWN_SECTIONS:
                raise ValidationError(
                    _(
                        "Row %(row)s, column %(column)s: this database cannot "
                        "import a '%(section)s' block -- the module that plans "
                        "it is not installed.",
                        row=row_number,
                        column=column_letter(column),
                        section=as_text(value),
                    )
                )
            index += self._push_task(cells, index, row_number)

    def _push_task(self, cells, index, row_number):
        """Add the task at ``cells[index]``; return how many cells it used."""
        column, value = cells[index]
        used = 1
        name = as_text(value)
        if normalize_label(value) in TASK_KEYWORDS and index + 1 < len(cells):
            # "Task | Produse" names a task called Produse, which the keyword
            # is there to disambiguate from the section of the same name.
            following = cells[index + 1][1]
            if normalize_label(following) not in TASK_KEYWORDS:
                name = as_text(following)
                used = 2
        if not name:
            raise ValidationError(
                _(
                    "Row %(row)s, column %(column)s: a task needs a name.",
                    row=row_number,
                    column=column_letter(column),
                )
            )
        # A date next to the name is the task's own deadline.  Only a date is
        # taken: anything else at this position is a nested task, and a task
        # name never reads as a date.
        deadline = None
        following = cells[index + used] if index + used < len(cells) else None
        if following is not None and looks_like_date(following[1]):
            deadline = to_date(following[1], row_number, following[0])
            used += 1
        node = {
            "name": name,
            "deadline": deadline,
            "depth": column,
            "row": row_number,
            "children": [],
            "sections": [],
        }
        parent = self._enclosing_task(column)
        (parent["children"] if parent else self.tasks).append(node)
        self._open_tasks.append(node)
        self._section = None
        return used

    def _open_section(self, key, column, row_number):
        section = {
            "key": key,
            "depth": column,
            "row": row_number,
            "items": [],
        }
        parent = self._enclosing_task(column)
        (parent["sections"] if parent else self.sections).append(section)
        self._section = section

    def _add_item(self, item):
        self._section["items"].append(item)

    def _enclosing_task(self, column):
        """Deepest open task the row at ``column`` sits inside of.

        Anything at or right of ``column`` is closed on the way: a section back
        at the indentation of a sub-task belongs to that sub-task's parent.
        """
        while self._open_tasks and self._open_tasks[-1]["depth"] >= column:
            self._open_tasks.pop()
        return self._open_tasks[-1] if self._open_tasks else None

    def _is_legend(self, cells):
        """Whether the row only labels the columns.

        Two cells at least: a single ``Task`` in column A is a task called
        "Task", which is exactly what the template's own example uses.
        """
        return len(cells) > 1 and all(
            normalize_label(value) in LEGEND_LABELS
            or normalize_label(value) in TASK_KEYWORDS
            for _index, value in cells
        )


def _cells(line):
    """``(index, value)`` of the filled cells of ``line``, left to right."""
    return [
        (index, value)
        for index, value in enumerate(line or [])
        if as_text(value) != ""
    ]


def _next_filled(line, start):
    """Index of the first filled cell of ``line`` at or after ``start``."""
    for index in range(start, len(line or [])):
        if as_text(line[index]) != "":
            return index
    return None


def _at(line, index):
    if index is None or index < 0 or index >= len(line or []):
        return ""
    value = line[index]
    return "" if value is None or value is False else value


def _read_item(line, name_column, row_number):
    """One resource line: a name, a quantity, a unit cost and a planned date.

    Four columns are read here and no more.  The row itself is kept whole in
    ``cells``, with the column its name started in, so a module that wants a
    column of its own can read it with :func:`item_cell` without this function
    having to know what that column means.
    """
    qty_column = name_column + 1
    cost_column = name_column + 2
    date_column = name_column + 3
    raw_cost = _at(line, cost_column)
    raw_date = _at(line, date_column)
    if raw_cost != "" and raw_date == "" and looks_like_date(raw_cost):
        # A block planned with a date but no cost still lines up: a date in the
        # cost column is read as the date, since a cost never looks like one.
        raw_cost, raw_date = "", raw_cost
    cost = to_float(raw_cost, "cost", row_number, {"cost": cost_column})
    return {
        "name": as_text(_at(line, name_column)),
        "row": row_number,
        "qty": to_float(
            _at(line, qty_column), "qty", row_number, {"qty": qty_column}
        ),
        "cost": cost,
        # Neither an empty cell nor a zero is a price of nothing: both mean the
        # file names no price, and the line keeps the one the system has -- the
        # product's cost price, the machine's cost per hour, and so on.
        "has_cost": raw_cost != "" and cost != 0.0,
        "date": to_date(raw_date, row_number, date_column),
        # Same again for the date: an empty cell keeps the one the line has.
        "has_date": raw_date != "",
        # The row as it was read, and where this resource started in it.
        "cells": list(line or []),
        "name_column": name_column,
    }


# Columns 0 to 3 of a resource are read above; a module adding one of its own
# starts here, so two of them never silently pick the same column.
FIRST_FREE_COLUMN = 4


def item_cell(item, offset):
    """The cell ``offset`` columns right of the resource's name, verbatim.

    Verbatim, not through ``as_text``: that trims the ends, which is right for
    a name about to be looked up and wrong for anything meant to be stored as
    the planner typed it.  Where a column tells two plans of one resource
    apart, "radier" and "radier " have to stay two different things, and the
    file is the only place that difference can be written.
    """
    value = _at(item["cells"], item["name_column"] + offset)
    if value is None or value is False:
        return ""
    return value if isinstance(value, str) else as_text(value)
