# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SoftSRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Spreadsheet helpers shared by the construction site import flows.

``xlrd`` dropped OOXML support in version 2.0, so it only reads legacy .xls
(OLE2) workbooks and raises ``XLRDError("Excel xlsx file; not supported")`` for
everything a recent Excel produces.  The readers below pick a library based on
the file signature -- ``openpyxl`` for .xlsx, ``xlrd`` for .xls -- and return
rows that behave the same either way, so callers never have to care which
format the user uploaded.

Column positions are resolved from the header row when it can be recognised,
which is what lets the same code read templates that carry a unit of measure
column and older ones that do not.
"""

import base64
import datetime
import io
import logging
import unicodedata

from odoo import _
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

XLSX_SIGNATURE = b"PK\x03\x04"
XLS_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

# Canonical layout of the import template, kept in sync with
# ``project.task.product.import._rowDict`` and its overrides.
DEFAULT_COLUMNS = {
    "product": 0,
    "task": 1,
    "qty": 2,
    "product_uom": 3,
    "hours_qty": 4,
    "hours_cost": 5,
    "ehours_qty": 6,
    "ehours_cost": 7,
    "description": 8,
}

# Header labels recognised per column, normalised the same way as the file's
# own header cells (lower case, no diacritics, single spaces).
HEADER_ALIASES = {
    "product": ("produs", "produse", "product", "material", "materiale",
                "denumire", "denumire produs", "articol"),
    "task": ("task", "tasc", "sarcina", "activitate", "subtask"),
    "qty": ("cantitate", "cant", "qty", "quantity"),
    "product_uom": ("unitate masura", "unitate de masura", "unitatea de masura",
                    "um", "u m", "unitate", "uom", "unit"),
    "hours_qty": ("ore manopera", "ore manopera plan", "manopera", "nr ore",
                  "numar ore", "ore"),
    "hours_cost": ("cost ora manopera", "cost manopera", "tarif manopera"),
    "ehours_qty": ("ore echipament", "ore echipamente", "ore utilaj",
                   "ore utilaje", "echipament", "utilaj"),
    "ehours_cost": ("cost ora echipament", "cost echipament",
                    "cost ora utilaj", "cost utilaj", "tarif echipament"),
    "description": ("descriere", "description"),
}

# A bare "Cost Ora" is ambiguous -- the template uses that same label twice,
# once after the manpower hours and once after the equipment hours -- so it is
# bound to whichever hours column came before it.
AMBIGUOUS_COST_LABELS = ("cost ora", "cost", "pret ora", "pret", "tarif ora",
                         "tarif", "cost unitar")
COST_OF_HOURS = {"hours_qty": "hours_cost", "ehours_qty": "ehours_cost"}

# Used to name a column in error messages when the header gave us nothing.
COLUMN_NAMES = {
    "product": "Product",
    "task": "Task",
    "qty": "Quantity",
    "product_uom": "Unit of Measure",
    "hours_qty": "Manpower Hours",
    "hours_cost": "Manpower Cost per Hour",
    "ehours_qty": "Equipment Hours",
    "ehours_cost": "Equipment Cost per Hour",
    "cost": "Planned Unit Cost",
    "description": "Description",
}


def normalize_label(value):
    """Lower-case ``value``, drop diacritics and collapse whitespace."""
    if value is None or value is False:
        return ""
    if not isinstance(value, str):
        value = str(value)
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(
        char for char in decomposed if not unicodedata.combining(char)
    )
    for separator in ("/", "\\", ".", "-", "_", ":"):
        without_accents = without_accents.replace(separator, " ")
    return " ".join(without_accents.lower().split())


def column_letter(index):
    """Spreadsheet name of a zero based column index (0 -> A, 26 -> AA)."""
    letters = ""
    index += 1
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def column_label(columns, key):
    """Describe the ``key`` column for an error message."""
    name = COLUMN_NAMES.get(key, key)
    index = (columns or {}).get(key)
    if index is None:
        return name
    return "%s (%s)" % (column_letter(index), name)


def detect_columns(header, defaults=None):
    """Resolve column positions from ``header``.

    Returns a ``(columns, from_header)`` tuple.  When the header cannot be
    recognised, ``defaults`` is handed back unchanged so files without a usable
    header row keep importing the way they always have.  When it is recognised,
    only the columns actually present are returned: a template without a unit of
    measure column must not leave ``product_uom`` pointing at whatever else sits
    in that position.
    """
    found = {}
    last_hours = None
    for index, raw_label in enumerate(header or []):
        label = normalize_label(raw_label)
        if not label:
            continue
        for key, aliases in HEADER_ALIASES.items():
            if label in aliases:
                found.setdefault(key, index)
                if key in COST_OF_HOURS:
                    last_hours = key
                break
        else:
            if label in AMBIGUOUS_COST_LABELS and last_hours:
                found.setdefault(COST_OF_HOURS[last_hours], index)
                last_hours = None
    # Without these two the row is more likely data than a header.
    if "product" not in found or "qty" not in found:
        return dict(defaults or DEFAULT_COLUMNS), False
    return found, True


def cell(line, columns, key):
    """Value of the ``key`` column of ``line``, or ``''`` when it is absent."""
    index = (columns or {}).get(key)
    if index is None or index < 0 or index >= len(line):
        return ""
    value = line[index]
    if value is None or value is False:
        return ""
    return value


def as_text(value):
    """Text of a cell, so lookups do not depend on which library read the file.

    ``xlrd`` hands back every number as a float while ``openpyxl`` keeps whole
    numbers as ints, and a task or product code written as ``12`` has to be
    found either way -- not looked up as ``12.0`` from one format and ``12``
    from the other.
    """
    if value is None or value is False or value == "":
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def to_float(value, key, row_number=0, columns=None):
    """Read ``value`` as a number, treating an empty cell as zero.

    Anything else raises a message naming the row and the column, because the
    bare ``ValueError`` this replaces told the user nothing about where in a
    several hundred row file to look.
    """
    if value == "" or value is None or value is False:
        return 0.0
    if isinstance(value, str):
        text = value.strip()
        # Romanian files are routinely typed with a decimal comma.
        if text.count(",") == 1 and "." not in text:
            text = text.replace(",", ".")
        value = text
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValidationError(
            _(
                "Row %(row)s, column %(column)s: %(value)s is not a number.\n\n"
                "Check that the columns of the file are in the order the "
                "template expects.",
                row=row_number,
                column=column_label(columns, key),
                value=repr(value),
            )
        )


DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d",
                "%d.%m.%y", "%d/%m/%y", "%Y-%m-%d %H:%M:%S")

# Excel counts days from 1900-01-01 but keeps a 29 February 1900 that never
# existed, so serial 1 is 1900-01-01 only if the epoch is put two days earlier.
EXCEL_EPOCH = datetime.date(1899, 12, 30)


def fold(value):
    """Lower case, diacritics folded, ends trimmed -- for comparing names.

    Postgres folds neither case nor diacritics on its own: ``=`` is exact and
    ``ilike`` only ignores case, so "Sarcina" and "Sarcină" are two different
    strings to it unless the unaccent extension is installed.  Names are
    therefore compared here, in Python.
    """
    if value == "" or value is None or value is False:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(value))
    without_accents = "".join(
        char for char in decomposed if not unicodedata.combining(char)
    )
    return without_accents.strip().lower()


# The plain letters a Romanian diacritic is built on: a (ă â), i (î), s (ș),
# t (ț).  Both directions have to work -- a file typed without diacritics
# finding the accented name in the database is the common one, and it is the
# direction a pattern built only from the file's own accents would miss.
DIACRITIC_ROOTS = "aist"


def like_pattern(value):
    """``value`` as an ``ilike`` pattern that ignores diacritics.

    ``_`` matches any single character, so one query finds "Sarcina" and
    "Sarcină" alike with no database extension.  Deliberately loose: what the
    wildcards let through is thrown out afterwards by comparing :func:`fold`
    values, so the looseness costs candidates to check, never correctness.
    """
    pattern = []
    for char in str(value or ""):
        if char in "%_\\":
            # A wildcard inside a name is a literal, not a wildcard.
            pattern.append("\\" + char)
        elif ord(char) > 127 or fold(char) in DIACRITIC_ROOTS:
            pattern.append("_")
        else:
            pattern.append(char)
    return "".join(pattern)


def to_date(value, row_number=0, column=None):
    """Read ``value`` as a date, or ``None`` for an empty cell.

    A date cell reaches us as a ``datetime`` from openpyxl, as a serial number
    from xlrd, and as free text from anyone who formatted the column as text --
    all three have to end up as the same date.
    """
    if value == "" or value is None or value is False:
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return EXCEL_EPOCH + datetime.timedelta(days=int(value))
    text = str(value).strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    raise ValidationError(
        _(
            "Row %(row)s, column %(column)s: %(value)s is not a date.\n\n"
            "Write it as 2026-03-01 or 01.03.2026, or leave the cell empty.",
            row=row_number,
            column=column_letter(column) if column is not None else "",
            value=repr(value),
        )
    )


def looks_like_date(value):
    """Whether ``value`` would be read as a date rather than as a name.

    A serial number is deliberately *not* a date here: told apart from text
    only by being a number, it would turn a quantity into a date.
    """
    if isinstance(value, (datetime.datetime, datetime.date)):
        return True
    if not isinstance(value, str):
        return False
    text = value.strip()
    return any(_parses(text, fmt) for fmt in DATE_FORMATS)


def _parses(text, date_format):
    try:
        datetime.datetime.strptime(text, date_format)
    except ValueError:
        return False
    return True


def is_blank(line):
    """Whether ``line`` holds no value at all."""
    return not any(normalize_label(value) for value in line or [])


def _rows_from_xlsx(raw, sheet_index):
    try:
        import openpyxl
    except ImportError:
        raise ValidationError(
            _(
                "This is a .xlsx file and the 'openpyxl' Python library is not "
                "installed on the server. Ask your administrator to install it, "
                "or save the file as .xls before importing it."
            )
        )
    try:
        workbook = openpyxl.load_workbook(
            io.BytesIO(raw), read_only=True, data_only=True
        )
    except Exception as error:
        _logger.warning("Cannot open the uploaded .xlsx file", exc_info=True)
        raise ValidationError(
            _(
                "The uploaded file looks like a .xlsx workbook but could not be "
                "read: %s",
                error,
            )
        )
    try:
        try:
            sheet = workbook.worksheets[sheet_index]
        except IndexError:
            raise ValidationError(
                _("The workbook has no sheet at position %s.", sheet_index + 1)
            )
        width = sheet.max_column or 0
        # max_col keeps every row the same length, the way xlrd's ncols does.
        return [
            ["" if item.value is None else item.value for item in row]
            for row in sheet.iter_rows(min_col=1, max_col=width)
        ]
    finally:
        workbook.close()


def _rows_from_xls(raw, sheet_index):
    try:
        import xlrd
    except ImportError:
        raise ValidationError(
            _(
                "This is a legacy .xls file and the 'xlrd' Python library is "
                "not installed on the server."
            )
        )
    try:
        workbook = xlrd.open_workbook(file_contents=raw)
        sheet = workbook.sheet_by_index(sheet_index)
    except xlrd.XLRDError as error:
        _logger.warning(
            "Cannot open the uploaded .xls file: %s", error, exc_info=True
        )
        raise ValidationError(
            _("The uploaded .xls file could not be read: %s", error)
        )
    return [
        [sheet.cell(row, col).value for col in range(sheet.ncols)]
        for row in range(sheet.nrows)
    ]


def read_rows(data, sheet_index=0):
    """Rows of one sheet of the base64 encoded workbook ``data``, header first."""
    if not data:
        raise ValidationError(_("Please choose a file to import!"))
    raw = base64.b64decode(data)
    if raw.startswith(XLSX_SIGNATURE):
        rows = _rows_from_xlsx(raw, sheet_index)
    elif raw.startswith(XLS_SIGNATURE):
        rows = _rows_from_xls(raw, sheet_index)
    else:
        _logger.warning(
            "Unsupported import file: %s bytes starting with %r",
            len(raw),
            raw[:8],
        )
        raise ValidationError(
            _(
                "Unsupported file format: only Excel workbooks (.xls, .xlsx) "
                "can be imported. Open the file and save it as .xlsx, then "
                "import it again."
            )
        )
    while rows and is_blank(rows[-1]):
        rows.pop()
    return rows


def read_table(data, defaults=None, sheet_index=0):
    """Return ``(columns, rows)`` for the uploaded workbook ``data``.

    ``rows`` never contains the header row, and blank rows are dropped so a
    stray empty line in the middle of the file cannot turn into a product with
    no name.
    """
    rows = read_rows(data, sheet_index=sheet_index)
    if not rows:
        raise ValidationError(_("The imported file is empty."))
    columns, from_header = detect_columns(rows[0], defaults)
    if not from_header:
        _logger.info(
            "No recognisable header row in the imported file, falling back to "
            "the default column layout %s",
            columns,
        )
    return columns, [line for line in rows[1:] if not is_blank(line)]
