"""Generează JSON-urile dashboard-urilor de șantier (stil Odoo: centrat, aerisit).

Rulare (din rădăcina repo-ului):
    python3 construction_site_dashboard/tools/gen_dashboards.py .

Fiecare dashboard: conținut centrat (lățime ~1100 px), cel mult 3 carduri pe rând,
secțiuni cu titlu subliniat, câte un grafic lat sau două pe rând.
"""
import json
import os
import sys
import uuid

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
VERSION = "18.5.10"
WIDTH = 1100
GAP = 24

TITLE_COLOR = "#01666B"
TEXT = "#434343"
MUTED = "#64748B"
BG = {"blue": "#EFF6FF", "green": "#F0FDF4", "red": "#FEF2F2", "amber": "#FFFBEB", "grey": "#F8FAFC"}
GOOD_UP = {"baselineColorUp": "#00A04A", "baselineColorDown": "#DC6965"}
BAD_UP = {"baselineColorUp": "#DC6965", "baselineColorDown": "#00A04A"}
RED, AMBER, GREEN, BLUE, SLATE = "#DC2626", "#F59E0B", "#16A34A", "#3B82F6", "#94A3B8"

NUM, PCT, DEC = "1", "2", "3"
FORMATS = {NUM: "#,##0", PCT: "0%", DEC: "#,##0.0"}
STYLES = {
    "title": {"textColor": TITLE_COLOR, "bold": True, "fontSize": 18, "verticalAlign": "middle"},
    "section": {"textColor": TITLE_COLOR, "bold": True, "fontSize": 14, "verticalAlign": "bottom"},
    "hint": {"textColor": MUTED, "fontSize": 9, "italic": True, "verticalAlign": "top"},
    "head": {"bold": True, "fontSize": 11, "textColor": TEXT, "verticalAlign": "middle"},
    "head_r": {"bold": True, "fontSize": 11, "textColor": TEXT, "verticalAlign": "middle", "align": "right"},
    "cell": {"textColor": TEXT, "verticalAlign": "middle"},
    "bold": {"bold": True, "textColor": TEXT, "verticalAlign": "middle"},
}
STYLE_IDS = {name: str(i + 1) for i, name in enumerate(STYLES)}
BORDERS = {"1": {"bottom": {"style": "thin", "color": "#CCCCCC"}},
           "2": {"bottom": {"style": "thin", "color": "#E5E7EB"}}}

_UID_NAMESPACE = uuid.UUID("6f1d3a52-8c1e-4f0e-9b2a-2c7d6e5f4a10")


class Ids:
    """Identificatori stabili: aceeași regenerare produce același JSON."""

    def __init__(self, prefix):
        self.prefix, self.n = prefix, 0

    def __call__(self):
        self.n += 1
        return str(uuid.uuid5(_UID_NAMESPACE, f"{self.prefix}:{self.n}"))


def col(i):
    s, i = "", i + 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


# ---------------------------------------------------------------------------
class Sheet:
    def __init__(self, ids, name, widths, visible=True):
        self.ids = ids
        if visible and sum(widths) != WIDTH:
            # conținutul e centrat doar dacă foaia are exact lățimea graficelor
            widths = [widths[0] + WIDTH - sum(widths)] + list(widths[1:])
        self.widths = widths
        self.data = {
            "id": ids(), "name": name, "colNumber": len(widths), "rowNumber": 200,
            "rows": {}, "cols": {str(i): {"size": w} for i, w in enumerate(widths)},
            "merges": [], "cells": {}, "styles": {}, "formats": {}, "borders": {},
            "conditionalFormats": [], "dataValidationRules": [], "figures": [], "tables": [],
            "areGridLinesVisible": False, "isVisible": visible,
            "headerGroups": {"ROW": [], "COL": []}, "comments": {},
        }
        self.row = 0  # rândul curent (0-based)

    # celule ---------------------------------------------------------------
    def cell(self, ref, content, style=None, fmt=None):
        if isinstance(content, str) and content.startswith("="):
            content = content.replace(";", ",")
        self.data["cells"][ref] = content
        if style:
            self.data["styles"][ref] = STYLE_IDS[style]
        if fmt:
            self.data["formats"][ref] = fmt

    def size(self, row, px):
        self.data["rows"][str(row)] = {"size": px}

    def border(self, rng, border="1"):
        self.data["borders"][rng] = border

    def cf(self, rng, rule):
        self.data["conditionalFormats"].append({"id": self.ids(), "ranges": [rng], "rule": rule})

    # blocuri de layout ----------------------------------------------------
    def spacer(self, px=16):
        self.size(self.row, px)
        self.row += 1

    def title(self, text, hint=None, link=None):
        self.size(self.row, 44)
        self.cell(f"A{self.row + 1}", f"[{text}]({link})" if link else text, "title")
        self.row += 1
        if hint:
            self.size(self.row, 26)
            self.cell(f"A{self.row + 1}", hint, "hint")
            self.row += 1
        self.spacer(10)

    def section(self, text, link=None, hint=None):
        self.spacer(18)
        self.size(self.row, 40)
        self.cell(f"A{self.row + 1}", f"[{text}]({link})" if link else text, "section")
        self.border(f"A{self.row + 1}:{col(len(self.widths) - 1)}{self.row + 1}")
        self.row += 1
        if hint:
            self.size(self.row, 24)
            self.cell(f"A{self.row + 1}", hint, "hint")
            self.row += 1
        self.spacer(10)

    def _place(self, data, x, width, height, menu, menus):
        fid = self.ids()
        data["chartId"] = fid
        self.data["figures"].append({
            "id": fid, "width": width, "height": height, "tag": "chart", "data": data,
            "offset": {"x": x, "y": 0}, "col": 0, "row": self.row,
        })
        if menu:
            menus[fid] = menu

    def _reserve(self, height):
        self.size(self.row, height)
        self.row += 1

    def cards(self, cards, menus, menu=None):
        """Cel mult 3 carduri pe rând, distribuite pe toată lățimea."""
        for start in range(0, len(cards), 3):
            chunk = cards[start:start + 3]
            width = (WIDTH - GAP * (len(chunk) - 1)) // len(chunk)
            for i, card in enumerate(chunk):
                self._place(card, i * (width + GAP), width, 112, menu, menus)
            self._reserve(112)
            self.spacer(GAP)

    def charts(self, charts, menus, height=320):
        """Un grafic pe toată lățimea sau două alăturate. charts = [(data, menu)]."""
        width = (WIDTH - GAP * (len(charts) - 1)) // len(charts)
        for i, (data, menu) in enumerate(charts):
            self._place(data, i * (width + GAP), width, height, menu, menus)
        self._reserve(height)

    def table(self, header, rows, styles=None):
        """header: [(text, style)], rows: [[(content, fmt)]]; întoarce (prim, ultim) rând 1-based."""
        self.size(self.row, 34)
        for i, (text, style) in enumerate(header):
            self.cell(f"{col(i)}{self.row + 1}", text, style)
        self.border(f"A{self.row + 1}:{col(len(header) - 1)}{self.row + 1}")
        self.row += 1
        first = self.row + 1
        for r in rows:
            self.size(self.row, 30)
            for i, (content, fmt) in enumerate(r):
                self.cell(f"{col(i)}{self.row + 1}", content, "cell" if i else "bold", fmt)
            self.border(f"A{self.row + 1}:{col(len(header) - 1)}{self.row + 1}", "2")
            self.row += 1
        return first, self.row


# ---------------------------------------------------------------------------
def scorecard(title, key, color, baseline=None, mode="text", descr="", colors=GOOD_UP):
    data = {"type": "scorecard", "title": {"text": title, "bold": True, "color": TEXT},
            "keyValue": key, "background": BG[color], "humanize": False,
            "baselineMode": mode, "baselineDescr": {"text": descr}, **colors}
    if baseline:
        data["baseline"] = baseline
    return data


def odoo_chart(kind, title, model, measure, group_by, matching, domain=None, order=None,
               legend="none", stacked=False, cumulative=False):
    mode = kind.split("_")[1]
    return {
        "type": kind, "title": {"text": title, "color": TEXT}, "background": "#FFFFFF",
        "legendPosition": legend,
        "metaData": {"groupBy": group_by, "measure": measure, "order": order, "resModel": model,
                     "cumulatedStart": False, **({"mode": mode} if kind != "odoo_pie" else {})},
        "searchParams": {"comparison": None, "context": {"group_by": []}, "domain": domain or [],
                         "groupBy": group_by, "orderBy": []},
        "dataSets": [{}], "verticalAxisPosition": "left", "stacked": stacked,
        "cumulative": cumulative, "cumulatedStart": False, "fieldMatching": matching,
    }


def bar(title, series, labels, legend="top", horizontal=False, stacked=False):
    """series: [(range, color)]; primul rând din fiecare interval e titlul seriei."""
    return {"type": "bar", "title": {"text": title, "color": TEXT}, "background": "#FFFFFF",
            "legendPosition": legend, "stacked": stacked, "aggregated": False,
            "horizontal": horizontal,
            "dataSets": [{"dataRange": r, **({"backgroundColor": c} if c else {})} for r, c in series],
            "dataSetsHaveTitle": True, "labelRange": labels, "axesDesign": {}}


def line(title, series, labels):
    return {"type": "line", "title": {"text": title, "color": TEXT}, "background": "#FFFFFF",
            "legendPosition": "top", "stacked": False, "aggregated": False, "labelsAsText": True,
            "fillArea": False,
            "dataSets": [{"dataRange": r, **({"backgroundColor": c} if c else {})} for r, c in series],
            "dataSetsHaveTitle": True, "labelRange": labels, "axesDesign": {}}


def _dimension(name):
    """`date:month` -> {"fieldName": "date", "granularity": "month"} (format Odoo 19)."""
    field, _sep, granularity = name.partition(":")
    return {"fieldName": field, "order": "asc", "granularity": granularity} if granularity else {"fieldName": field}


def _measure(measure):
    """`field` sau (`field`, „etichetă afișată”)."""
    field, label = measure if isinstance(measure, tuple) else (measure, None)
    return {"id": field, "fieldName": field, **({"userDefinedName": label} if label else {})}


def pivot(pid, model, measures, matching, rows=(), columns=(), domain=None, sort=None, name=""):
    return {"type": "ODOO", "id": pid, "formulaId": pid, "name": name or model, "model": model,
            "domain": domain or [], "context": {},
            "rows": [_dimension(r) for r in rows], "columns": [_dimension(c) for c in columns],
            "measures": [_measure(m) for m in measures],
            "fieldMatching": matching,
            "sortedColumn": {"measure": sort, "order": "desc", "domain": []} if sort else None}


def odoo_list(lid, model, columns, matching, domain=None, order=None, name=""):
    return {"id": lid, "name": name or model, "model": model, "domain": domain or [],
            "context": {}, "columns": columns,
            "orderBy": [{"name": f, "asc": asc} for f, asc in (order or [])],
            "fieldMatching": matching}


def menu_link(xmlid):
    return f"odoo://ir_menu_xml_id/{xmlid}"


class Data:
    """Foaie ascunsă cu valorile folosite de carduri și grafice."""

    def __init__(self, ids):
        self.sheet = Sheet(ids, "Date", [260, 140, 140, 140, 140, 140], visible=False)
        self.row = 0
        self.refs = {}

    def add(self, key, formula, fmt=NUM, label=None):
        self.row += 1
        self.sheet.cell(f"A{self.row}", label or key)
        self.sheet.cell(f"B{self.row}", formula.format(**self.local()), fmt=fmt)
        self.refs[key] = f"Date!B{self.row}"
        return self.refs[key]

    def local(self):
        return {k: v.replace("Date!", "") for k, v in self.refs.items()}

    def block(self, header, rows):
        """Tabel cu titluri de serii pe primul rând; întoarce (rând antet, ultim rând)."""
        self.row += 2
        top = self.row
        for i, h in enumerate(header):
            self.sheet.cell(f"{col(i)}{top}", h)
        for r in rows:
            self.row += 1
            for i, v in enumerate(r):
                self.sheet.cell(f"{col(i)}{self.row}", v.format(**self.local()) if isinstance(v, str) else v,
                                fmt=NUM if i else None)
        return top, self.row


def spreadsheet(sheets, pivots=None, lists=None, filters=None, menus=None):
    return {
        "version": VERSION, "sheets": [s.data for s in sheets],
        "styles": {STYLE_IDS[k]: v for k, v in STYLES.items()}, "formats": FORMATS, "borders": BORDERS,
        "revisionId": "START_REVISION", "uniqueFigureIds": True, "settings": {},
        "pivots": pivots or {}, "pivotNextId": len(pivots or {}) + 1,
        "customTableStyles": {}, "globalFilters": filters or [],
        "lists": lists or {}, "listNextId": len(lists or {}) + 1,
        "chartOdooMenusReferences": menus or {},
    }


# ---------------------------------------------------------------------------
# Filtre globale
def rel(fid, label, model):
    return {"id": fid, "type": "relation", "label": label, "modelName": model,
            "defaultValueDisplayNames": []}


def date_filter(fid, default=None):
    f = {"id": fid, "type": "date", "label": "Perioadă"}
    if default:
        f["defaultValue"] = default
    return f


def matching(spec):
    """spec: {filter_id: (chain, type)}"""
    out = {}
    for fid, (chain, ftype) in spec.items():
        out[fid] = {"chain": chain, "type": ftype, **({"offset": 0} if ftype in ("date", "datetime") else {})}
    return out


M = "construction_site_dashboard."
PORTFOLIO = "construction.site.portfolio.report"
PRODUCT = "construction.site.product.profitability.report"
CASH = "construction.site.cash.report"
MATERIAL = "construction.site.material.report"
MENU_PORTFOLIO = M + "construction_site_portfolio_report_menu"
MENU_PRODUCT = M + "construction_site_product_profitability_report_menu"
MENU_CASH = M + "construction_site_cash_report_menu"
MENU_MATERIAL = M + "construction_site_material_report_menu"
MONTHS = ["Ian", "Feb", "Mar", "Apr", "Mai", "Iun", "Iul", "Aug", "Sep", "Oct", "Noi", "Dec"]
CATEGORIES = (("Manoperă", "employee"), ("Utilaje", "equipment"), ("Transport", "transport"),
              ("Subcontractare", "subcontracting"), ("Materiale", "material"))
YEAR = 'IFERROR(YEAR(INDEX(ODOO.FILTER.VALUE("Perioadă");1;1));YEAR(TODAY()))'


def add_state(ids, filters, targets, default=None):
    """Filtrul global „Stare șantier” (execuție / garanție / închis).

    targets: [(fieldMatching, lanț)] — „site_state” pe rapoartele cu mixin,
    „project_id.site_state” pe modelele legate de proiect.
    """
    fid = ids()
    flt = {"id": fid, "type": "selection", "label": "Stare șantier",
           "resModel": PORTFOLIO, "selectionField": "site_state"}
    if default:
        flt["defaultValue"] = {"operator": "in", "selectionValues": default}
    filters.append(flt)
    for target, chain in targets:
        target[fid] = {"chain": chain, "type": "selection"}
    return fid


def project_filters(ids, with_stage=True):
    f = {"project": ids(), "manager": ids(), "partner": ids()}
    filters = [rel(f["project"], "Șantier", "project.project"),
               rel(f["manager"], "Manager proiect", "res.users"),
               rel(f["partner"], "Client", "res.partner")]
    if with_stage:
        f["stage"] = ids()
        filters.append(rel(f["stage"], "Etapă proiect", "project.project.stage"))
    return f, filters


def project_matching(f, prefix="", stage=True):
    spec = {f["project"]: (f"{prefix}project_id" if prefix else "project_id", "many2one"),
            f["manager"]: (f"{prefix}user_id" if prefix else "user_id", "many2one"),
            f["partner"]: (f"{prefix}partner_id" if prefix else "partner_id", "many2one")}
    if stage and "stage" in f:
        spec[f["stage"]] = (f"{prefix}stage_id" if prefix else "stage_id", "many2one")
    return matching(spec)


# ===========================================================================
# 1. Portofoliu șantiere
def build_portfolio():
    ids = Ids("portfolio")
    f, filters = project_filters(ids)
    pm = project_matching(f)
    dash = Sheet(ids, "Portofoliu", [230, 150, 130, 90, 130, 110, 260])
    data = Data(ids)
    menus = {}
    for m in ("contract_value", "earned_value", "cost", "budget_at_progress", "forecast_margin",
              "planned_margin", "invoiced", "paid"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("progress_txt", '="progres "&TEXT(IFERROR({earned_value}/{contract_value};0);"0%")', None)
    data.add("budget_txt", '=TEXT(IFERROR({cost}/{budget_at_progress};0);"0%")&" din bugetul pentru progres"', None)
    risk_top, risk_last = data.block(
        ["Nivel", "Risc", "Atenție", "În grafic"],
        [["Șantiere"] + [f'=IFERROR(PIVOT.VALUE(2;"__count";"risk_level";"{k}");0)'
                         for k in ("2_risk", "1_warning", "0_ok")]])
    r = data.refs

    dash.title("Portofoliu șantiere", "Sume în moneda companiei. Progres = executat / contractat "
               "(sau facturat / venit planificat fără devize).", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Valoare contract", r["contract_value"], "blue", r["progress_txt"]),
        scorecard("Cost realizat", r["cost"], "red", r["budget_txt"]),
        scorecard("Marjă estimată la final", r["forecast_margin"], "green", r["planned_margin"],
                  "difference", "față de plan"),
    ], menus, MENU_PORTFOLIO)
    dash.section("Unde sunt problemele", menu_link(MENU_PORTFOLIO))
    dash.charts([
        (bar("Șantiere pe nivel de risc",
             [(f"Date!B{risk_top}:B{risk_last}", RED), (f"Date!C{risk_top}:C{risk_last}", AMBER),
              (f"Date!D{risk_top}:D{risk_last}", GREEN)], f"Date!A{risk_last}", legend="bottom"),
         MENU_PORTFOLIO),
        (odoo_chart("odoo_bar", "Marjă estimată la final pe șantier", PORTFOLIO, "forecast_margin",
                    ["project_id"], pm, order="ASC"), MENU_PORTFOLIO),
    ], menus)
    dash.section("Șantiere — clasificate după risc", menu_link(MENU_PORTFOLIO),
                 "Primele 12 șantiere, cele cu risc mai întâi. Motivul explică clasificarea.")
    columns = [("project_id", "Șantier", None), ("user_id", "Manager", None),
               ("contract_value", "Contract", NUM), ("progress", "Progres", PCT),
               ("forecast_margin", "Marjă estimată", NUM), ("risk_level", "Risc", None),
               ("risk_reason", "Motiv", None)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";"{lbl}")', "head_r" if fmt else "head")
              for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 13)])
    for text, fill, color in (("Risc", "#FDE2E1", "#B42318"), ("Atenție", "#FEF3C7", "#92400E"),
                              ("În grafic", "#DCFCE7", "#166534")):
        dash.cf(f"F{first}:F{last}", {"type": "CellIsRule", "operator": "containsText", "values": [text],
                                      "style": {"fillColor": fill, "textColor": color, "bold": True}})
    dash.cf(f"E{first}:E{last}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                                  "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(30)

    measures = ["contract_value", "earned_value", "cost", "budget_at_progress", "forecast_margin",
                "planned_margin", "invoiced", "paid"]
    pivots = {"1": pivot("1", PORTFOLIO, measures, pm, name="Totaluri"),
              "2": pivot("2", PORTFOLIO, ["__count"], pm, rows=["risk_level"], name="Risc")}
    lists = {"1": odoo_list("1", PORTFOLIO, [c for c, _, _ in columns], pm,
                            order=[("risk_level", False), ("cost_overrun", False)], name="Șantiere")}
    add_state(ids, filters, [(pm, "site_state")], ["execution"])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 2. Profitabilitate pe produs părinte
def build_product():
    ids = Ids("product")
    f, filters = project_filters(ids, with_stage=False)
    f["period"], f["categ"], f["product"] = ids(), ids(), ids()
    filters = [date_filter(f["period"])] + filters + [
        rel(f["categ"], "Categorie produs", "product.category"),
        rel(f["product"], "Produs", "product.product")]
    pm = {**project_matching(f, stage=False), **matching({
        f["period"]: ("date", "date"), f["categ"]: ("product_categ_id", "many2one"),
        f["product"]: ("product_id", "many2one")})}
    dash = Sheet(ids, "Produse", [330, 120, 120, 120, 140, 90, 180])
    data = Data(ids)
    menus = {}
    for m in ("contract_value", "earned_value", "cost", "margin", "forecast_margin"):
        data.add(m, f'=PIVOT.VALUE(3;"{m}")')
    data.add("margin_txt", '="marjă "&TEXT(IFERROR({margin}/{earned_value};0);"0.0%")', None)
    data.add("forecast_txt", '="marjă "&TEXT(IFERROR({forecast_margin}/{contract_value};0);"0.0%")', None)
    data.add("progress_txt", '="progres "&TEXT(IFERROR({earned_value}/{contract_value};0);"0%")', None)
    categ = '"#product_categ_id"'
    top, last = data.block(
        ["Categorie", "Marjă realizată", "Marjă estimată la final"],
        [[f'=IFERROR(SUBSTITUTE(PIVOT.HEADER(4;{categ};{i});"None";"Fără categorie");"")',
          f'=IFERROR(PIVOT.VALUE(4;"margin";{categ};{i});0)',
          f'=IFERROR(PIVOT.VALUE(4;"forecast_margin";{categ};{i});0)'] for i in range(1, 11)])
    r = data.refs

    dash.title("Profitabilitate pe produse și categorii", "Produsul = linia din contract (task-ul principal, "
               "cu sub-task-urile lui). Sume în moneda companiei.", menu_link(MENU_PRODUCT))
    dash.cards([
        scorecard("Valoare contract", r["contract_value"], "blue", r["progress_txt"]),
        scorecard("Marjă realizată", r["margin"], "green", r["margin_txt"]),
        scorecard("Marjă estimată la final", r["forecast_margin"], "green", r["forecast_txt"]),
    ], menus, MENU_PRODUCT)

    dash.section("Profitabilitate pe categorii de produse", menu_link(MENU_PRODUCT),
                 "Categoriile cu cea mai mare valoare realizată întâi. Marja negativă e marcată cu roșu.")
    header = [("Categorie", "head"), ("Contract", "head_r"), ("Realizat", "head_r"), ("Cost", "head_r"),
              ("Marjă realizată", "head_r"), ("Marjă %", "head_r"), ("Marjă estimată", "head_r")]
    rows = []
    for i in range(1, 11):
        name = f'PIVOT.HEADER(4;{categ};{i})'

        def v(measure, i=i):
            return f'PIVOT.VALUE(4;"{measure}";{categ};{i})'

        def guard(expr, name=name):
            return f'=IFERROR(IF({name}="";"";{expr});"")'

        rows.append([(f'=IFERROR(SUBSTITUTE({name};"None";"Fără categorie");"")', None), (guard(v("contract_value")), NUM),
                     (guard(v("earned_value")), NUM), (guard(v("cost")), NUM), (guard(v("margin")), NUM),
                     (guard(f'IFERROR({v("margin")}/{v("earned_value")};0)'), PCT),
                     (guard(v("forecast_margin")), NUM)])
    first, last_row = dash.table(header, rows)
    for column in ("E", "F", "G"):
        dash.cf(f"{column}{first}:{column}{last_row}", {
            "type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
            "style": {"textColor": "#B42318", "bold": True}})
    dash.cf(f"C{first}:C{last_row}", {"type": "DataBarRule", "color": 13299967,
                                      "rangeValues": f"C{first}:C{last_row}"})
    dash.spacer(GAP)
    dash.charts([(bar("Marjă realizată și estimată pe categorii",
                      [(f"Date!B{top}:B{last}", GREEN), (f"Date!C{top}:C{last}", SLATE)],
                      f"Date!A{top + 1}:A{last}"), MENU_PRODUCT)], menus, height=320)

    dash.section("Produsele cu cea mai mare marjă", menu_link(MENU_PRODUCT))
    dash.charts([
        (odoo_chart("odoo_bar", "Marjă realizată pe produs", PRODUCT, "margin", ["product_id"], pm,
                    [["product_id", "!=", False]], order="DESC"), MENU_PRODUCT),
        (odoo_chart("odoo_bar", "Marjă estimată la final pe produs", PRODUCT, "forecast_margin", ["product_id"],
                    pm, [["product_id", "!=", False]], order="DESC"), MENU_PRODUCT),
    ], menus, height=300)
    dash.section("Drill-down: categorie → produs", menu_link(MENU_PRODUCT),
                 "Produsele fiecărei categorii. Click pe o valoare deschide task-urile din spate.")
    dash.cell(f"A{dash.row + 1}", "=PIVOT(1;24)")
    dash.row += 27
    dash.section("Șantier → categorie", menu_link(MENU_PRODUCT))
    dash.cell(f"A{dash.row + 1}", "=PIVOT(2;30)")
    dash.row += 34

    pivots = {
        "1": pivot("1", PRODUCT, [("contract_value", "Contract"), ("earned_value", "Realizat"), ("cost", "Cost"),
                                  ("margin", "Marjă realizată"), ("forecast_margin", "Marjă estimată")], pm,
                   rows=["product_categ_id", "product_id"], sort="earned_value", name="Categorie → produs"),
        "2": pivot("2", PRODUCT, [("earned_value", "Realizat"), ("margin", "Marjă realizată"),
                                  ("forecast_margin", "Marjă estimată")], pm,
                   rows=["project_id", "product_categ_id"], sort="earned_value", name="Șantier → categorie"),
        "3": pivot("3", PRODUCT, ["contract_value", "earned_value", "cost", "margin", "forecast_margin"],
                   pm, name="Totaluri"),
        "4": pivot("4", PRODUCT, ["contract_value", "earned_value", "cost", "margin", "forecast_margin"],
                   pm, rows=["product_categ_id"], sort="earned_value", name="Pe categorie"),
    }
    add_state(ids, filters, [(pm, "site_state")])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 3. P&L companie
PL_ROWS = [
    ("Venituri din exploatare", ["income"], -1, False),
    ("Alte venituri", ["income_other"], -1, False),
    ("Total venituri", "=R1+R2", None, True),
    ("Costul vânzărilor", ["expense_direct_cost"], 1, False),
    ("Marjă brută", "=R3-R4", None, True),
    ("Cheltuieli de exploatare", ["expense"], 1, False),
    ("Amortizare", ["expense_depreciation"], 1, False),
    ("Total cheltuieli", "=R4+R6+R7", None, True),
    ("Profit net", "=R3-R8", None, True),
]


def _balance(accounts, sign, period, offset=0):
    prefix = "-" if sign < 0 else ""
    return f'={prefix}ODOO.BALANCE(ODOO.ACCOUNT.GROUP("{accounts[0]}");{period};{offset})'


def build_pl():
    ids = Ids("pl")
    period = ids()
    filters = [date_filter(period, "this_year")]
    dash = Sheet(ids, "P&L", [260, 105, 105, 105, 105, 140, 140, 140])
    data = Data(ids)
    menus = {}
    data.add("year", f"={YEAR}", None, "An")
    # lunar, pentru grafic
    top = data.row + 2
    data.sheet.cell(f"A{top}", "Lună")
    for i, (label, *_rest) in enumerate((PL_ROWS[2], PL_ROWS[7], PL_ROWS[8])):
        data.sheet.cell(f"{col(i + 1)}{top}", label)
    for mth in range(12):
        rr = top + 1 + mth
        period_ref = f'{mth + 1}&"/"&$B$1'
        data.sheet.cell(f"A{rr}", MONTHS[mth])
        income = (_balance(["income"], -1, period_ref)[1:] + "+"
                  + _balance(["income_other"], -1, period_ref)[1:])
        costs = "+".join(_balance([a], 1, period_ref)[1:]
                         for a in ("expense_direct_cost", "expense", "expense_depreciation"))
        data.sheet.cell(f"B{rr}", f"={income}", fmt=NUM)
        data.sheet.cell(f"C{rr}", f"={costs}", fmt=NUM)
        data.sheet.cell(f"D{rr}", f"=B{rr}-C{rr}", fmt=NUM)
    data.row = top + 12

    dash.title("Profit și pierdere — companie", "Solduri contabile pe tipuri de cont, din planul de conturi "
               "al companiei. Anul se alege din filtrul „Perioadă”.")
    # Tabelul trimestrial
    quarters = [f'"Q{q}/"&{data.refs["year"].replace("Date!", "Date!$")}' for q in range(1, 5)]
    year_ref = data.refs["year"].replace("Date!", "Date!$")
    header = [("Indicator", "head")] + [(f"T{q}", "head_r") for q in range(1, 5)] + [
        ("Total an", "head_r"), ("An anterior", "head_r"), ("Variație", "head_r")]
    cards_row = dash.row
    dash.row += 2  # loc pentru carduri
    dash.spacer(GAP)
    dash.section("Evoluție lunară")
    chart_row = dash.row
    dash.row += 1
    dash.section("Contul de profit și pierdere")
    rows, row_no = [], {}
    first = dash.row + 2
    for i, (label, accounts, sign, _bold) in enumerate(PL_ROWS):
        row_no[f"R{i + 1}"] = first + i
    for i, (label, accounts, sign, _bold) in enumerate(PL_ROWS):
        cells = [(label, None)]
        for c in range(1, 7):
            letter = col(c)
            if isinstance(accounts, str):
                formula = accounts
                for key in sorted(row_no, key=len, reverse=True):
                    formula = formula.replace(key, f"{letter}{row_no[key]}")
            elif c <= 4:
                formula = _balance(accounts, sign, quarters[c - 1])
            else:
                formula = _balance(accounts, sign, year_ref, 0 if c == 5 else -1)
            cells.append((formula, NUM))
        rr = first + i
        cells.append((f"=IFERROR((F{rr}-G{rr})/ABS(G{rr});0)", PCT))
        rows.append(cells)
    t_first, t_last = dash.table(header, rows)
    for i, (_l, _a, _s, bold) in enumerate(PL_ROWS):
        if bold:
            for c in range(8):
                dash.data["styles"][f"{col(c)}{t_first + i}"] = STYLE_IDS["bold"]
    net = row_no["R9"]
    dash.cf(f"B{net}:G{net}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                               "style": {"textColor": "#B42318", "fillColor": "#FDE2E1"}})
    dash.cf(f"H{t_first}:H{t_last}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                                      "style": {"textColor": "#B42318"}})
    dash.spacer(30)

    # Cardurile și graficul, plasate acum că știm rândurile tabelului
    pl = "'P&L'!"
    data.row += 1
    data.sheet.cell(f"A{data.row}", "Marjă netă")
    data.sheet.cell(f"B{data.row}", f'="marjă netă "&TEXT(IFERROR({pl}F{row_no["R9"]}/{pl}F{row_no["R3"]};0);"0.0%")')
    margin_txt = f"Date!B{data.row}"
    end_row = dash.row
    dash.row = cards_row
    dash.cards([
        scorecard("Venituri în an", f"{pl}F{row_no['R3']}", "blue", f"{pl}G{row_no['R3']}",
                  "difference", "față de anul anterior"),
        scorecard("Cheltuieli în an", f"{pl}F{row_no['R8']}", "red", f"{pl}G{row_no['R8']}",
                  "difference", "față de anul anterior", BAD_UP),
        scorecard("Profit net", f"{pl}F{row_no['R9']}", "green", margin_txt),
    ], menus, "account.menu_action_move_out_invoice_type")
    dash.row = chart_row
    dash.charts([(line("Venituri, cheltuieli și profit net pe lună",
                       [(f"Date!B{top}:B{top + 12}", BLUE), (f"Date!C{top}:C{top + 12}", RED),
                        (f"Date!D{top}:D{top + 12}", GREEN)], f"Date!A{top + 1}:A{top + 12}"),
                  "account.menu_action_move_out_invoice_type")], menus, height=300)
    dash.row = end_row
    return spreadsheet([dash, data.sheet], None, None, filters, menus)


# ===========================================================================
# 4. Fișă șantier
def build_site_sheet():
    ids = Ids("site")
    f, filters = project_filters(ids)
    pm = project_matching(f)
    dash = Sheet(ids, "Fișă", [300, 160, 160, 160, 160, 160])
    data = Data(ids)
    menus = {}
    measures = ["contract_value", "earned_value", "invoiced", "paid", "cost", "budget_at_progress",
                "forecast_margin", "planned_margin"]
    for m in measures:
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("progress", "=IFERROR({earned_value}/{contract_value};0)", PCT)
    data.add("progress_txt", '="din contract: "&TEXT({progress};"0%")', None)
    data.add("budget_txt", '=TEXT(IFERROR({cost}/{budget_at_progress};0);"0%")&" din bugetul pentru progres"', None)
    flow_top, flow_last = data.block(
        ["Etapă", "Contract", "Realizat", "Facturat", "Încasat"],
        [["Valoare", "={contract_value}", "={earned_value}", "={invoiced}", "={paid}"]])
    cat_top, cat_last = data.block(
        ["Categorie", "Planificat", "Realizat"],
        [[label, f'=PIVOT.VALUE(1;"{key}_planned_cost")', f'=PIVOT.VALUE(1;"{key}_cost")']
         for label, key in CATEGORIES])
    r = data.refs

    dash.title("Fișă șantier", "Alegeți șantierul din filtrul „Șantier”. Fără filtru, fișa arată "
               "totalul tuturor șantierelor.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Valoare realizată", r["earned_value"], "blue", r["progress_txt"]),
        scorecard("Cost realizat", r["cost"], "red", r["budget_txt"]),
        scorecard("Marjă estimată la final", r["forecast_margin"], "green", r["planned_margin"],
                  "difference", "față de plan"),
    ], menus, MENU_PORTFOLIO)
    dash.section("De la contract la încasare")
    dash.charts([
        (bar("Contract, realizat, facturat, încasat",
             [(f"Date!{col(i + 1)}{flow_top}:{col(i + 1)}{flow_last}", c)
              for i, c in enumerate((SLATE, BLUE, AMBER, GREEN))], f"Date!A{flow_last}"), MENU_PORTFOLIO),
        (bar("Buget pe categorii: planificat vs realizat",
             [(f"Date!B{cat_top}:B{cat_last}", SLATE), (f"Date!C{cat_top}:C{cat_last}", RED)],
             f"Date!A{cat_top + 1}:A{cat_last}"), MENU_PORTFOLIO),
    ], menus)
    dash.section("Produsele din contract", menu_link(MENU_PRODUCT),
                 "Câte un rând pe task principal; cele mai mari valori întâi.")
    columns = [("product_id", "Produs părinte", None), ("contract_value", "Contract", NUM),
               ("progress", "Progres", PCT), ("cost", "Cost realizat", NUM),
               ("margin", "Marjă realizată", NUM), ("forecast_margin", "Marjă estimată", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";"{lbl}")', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 11)])
    dash.cf(f"C{first}:C{last}", {"type": "DataBarRule", "color": 13299967, "rangeValues": f"C{first}:C{last}"})
    dash.cf(f"F{first}:F{last}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                                  "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(30)
    pivots = {"1": pivot("1", PORTFOLIO, measures + [f"{k}_cost" for _, k in CATEGORIES]
                         + [f"{k}_planned_cost" for _, k in CATEGORIES], pm, name="Șantier")}
    lists = {"1": odoo_list("1", PRODUCT, [c for c, _, _ in columns], pm,
                            order=[("contract_value", False)], name="Produse")}
    add_state(ids, filters, [(pm, "site_state")])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 5. Costuri pe categorii
def build_costs():
    ids = Ids("costs")
    f, filters = project_filters(ids)
    f["period"] = ids()
    filters = [date_filter(f["period"])] + filters
    pm = project_matching(f)
    cash_m = {**project_matching(f, stage=False), **matching({f["period"]: ("date", "date")}),
              f["stage"]: {"chain": "project_id.stage_id", "type": "many2one"}}
    dash = Sheet(ids, "Costuri", [250, 170, 170, 170, 170, 170])
    data = Data(ids)
    menus = {}
    for m in ("planned_cost", "cost", "estimated_cost", "budget_at_progress"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("used_txt", '=TEXT(IFERROR({cost}/{planned_cost};0);"0%")&" din bugetul total"', None)
    cat_top, cat_last = data.block(
        ["Categorie", "Planificat", "Realizat"],
        [[label, f'=PIVOT.VALUE(1;"{k}_planned_cost")', f'=PIVOT.VALUE(1;"{k}_cost")'] for label, k in CATEGORIES])
    r = data.refs
    dash.title("Costuri pe categorii", "Manoperă, utilaje, transport, subcontractare și materiale: "
               "planificat față de realizat. Sume în moneda companiei.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Cost planificat", r["planned_cost"], "grey"),
        scorecard("Cost realizat", r["cost"], "red", r["used_txt"]),
        scorecard("Cost estimat la final", r["estimated_cost"], "amber", r["planned_cost"], "difference",
                  "față de planificat", BAD_UP),
    ], menus, MENU_PORTFOLIO)
    dash.section("Planificat față de realizat")
    dash.charts([(bar("Pe categorii", [(f"Date!B{cat_top}:B{cat_last}", SLATE),
                                       (f"Date!C{cat_top}:C{cat_last}", RED)],
                      f"Date!A{cat_top + 1}:A{cat_last}"), MENU_PORTFOLIO)], menus, height=300)
    dash.section("Cost realizat pe lună", menu_link(MENU_CASH),
                 "Din înregistrările contabile ale proiectelor (pontaje, utilaje, facturi furnizori).")
    dash.charts([(odoo_chart("odoo_bar", "Cost realizat pe lună și categorie", CASH, "actual_out",
                             ["date:month", "category"], cash_m, [["actual_out", ">", 0]],
                             legend="top", stacked=True), MENU_CASH)], menus, height=320)
    dash.section("Cost realizat pe șantier și categorie", menu_link(MENU_PORTFOLIO))
    dash.cell(f"A{dash.row + 1}", "=PIVOT(2;20)")
    dash.row += 24
    pivots = {
        "1": pivot("1", PORTFOLIO, ["planned_cost", "cost", "estimated_cost", "budget_at_progress"]
                   + [f"{k}_cost" for _, k in CATEGORIES] + [f"{k}_planned_cost" for _, k in CATEGORIES],
                   pm, name="Totaluri"),
        "2": pivot("2", PORTFOLIO, [f"{k}_cost" for _, k in CATEGORIES], pm, rows=["project_id"],
                   sort="employee_cost", name="Pe șantier"),
    }
    add_state(ids, filters, [(pm, "site_state"), (cash_m, "site_state")], ["execution", "warranty"])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 6. Cash flow șantiere
def build_cash():
    ids = Ids("cash")
    f, filters = project_filters(ids, with_stage=False)
    f["period"] = ids()
    filters = [date_filter(f["period"], "this_year")] + filters
    cm = {**project_matching(f, stage=False), **matching({f["period"]: ("date", "date")})}
    dash = Sheet(ids, "Cash", [250, 170, 170, 170, 170, 170])
    data = Data(ids)
    menus = {}
    data.sheet.cell("A1", "An")
    data.sheet.cell("B1", f"={YEAR}")
    data.row = 1
    data.refs["year"] = "Date!B1"
    for m in ("invoiced_in", "paid_in", "actual_out", "planned_out"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("paid_txt", '=TEXT(IFERROR({paid_in}/{invoiced_in};0);"0%")&" din facturat"', None)
    data.add("net", "={paid_in}-{actual_out}")
    # Curba S: cumulat pe lunile anului
    top = data.row + 2
    for i, h in enumerate(["Lună", "Cost planificat", "Cost realizat", "Facturat", "Încasat"]):
        data.sheet.cell(f"{col(i)}{top}", h)
    for mth in range(12):
        rr = top + 1 + mth
        key = f"DATE($B$1;{mth + 1};1)"
        data.sheet.cell(f"A{rr}", MONTHS[mth])
        for i, m in enumerate(("planned_out", "actual_out", "invoiced_in", "paid_in")):
            c = col(i + 1)
            prev = f"+{c}{rr - 1}" if mth else ""
            data.sheet.cell(f"{c}{rr}", f'=IFERROR(PIVOT.VALUE(2;"{m}";"date:month";{key});0){prev}', fmt=NUM)
    last = top + 12
    r = data.refs
    dash.title("Cash flow șantiere", "Facturat și încasat (fără TVA) față de costuri, în moneda companiei. "
               "Anul se alege din filtrul „Perioadă”.", menu_link(MENU_CASH))
    dash.cards([
        scorecard("Facturat", r["invoiced_in"], "blue"),
        scorecard("Încasat", r["paid_in"], "green", r["paid_txt"]),
        scorecard("Cost realizat", r["actual_out"], "red", r["planned_out"], "difference",
                  "față de planificat", BAD_UP),
    ], menus, MENU_CASH)
    dash.section("Curba S — cumulat de la începutul anului", menu_link(MENU_CASH),
                 "Când încasatul rămâne sub costul realizat, șantierele se finanțează din banii firmei.")
    dash.charts([(line("Cumulat pe luni",
                       [(f"Date!B{top}:B{last}", SLATE), (f"Date!C{top}:C{last}", RED),
                        (f"Date!D{top}:D{last}", AMBER), (f"Date!E{top}:E{last}", GREEN)],
                       f"Date!A{top + 1}:A{last}"), MENU_CASH)], menus, height=340)
    dash.section("Încasări și costuri pe lună", menu_link(MENU_CASH))
    dash.charts([
        (odoo_chart("odoo_bar", "Încasat pe lună", CASH, "paid_in", ["date:month"], cm,
                    [["paid_in", ">", 0]]), MENU_CASH),
        (odoo_chart("odoo_bar", "Cost realizat pe lună", CASH, "actual_out", ["date:month"], cm,
                    [["actual_out", ">", 0]]), MENU_CASH),
    ], menus, height=280)
    dash.section("Facturat neîncasat pe șantier", menu_link(MENU_PORTFOLIO))
    pm = project_matching(f, stage=False)
    dash.charts([(odoo_chart("odoo_bar", "Facturat neîncasat", PORTFOLIO, "unpaid", ["project_id"], pm,
                             [["unpaid", ">", 0]], order="DESC"), MENU_PORTFOLIO)], menus, height=280)
    dash.spacer(30)
    pivots = {"1": pivot("1", CASH, ["invoiced_in", "paid_in", "actual_out", "planned_out"], cm, name="Totaluri"),
              "2": pivot("2", CASH, ["planned_out", "actual_out", "invoiced_in", "paid_in"], cm,
                         rows=["date:month"], name="Pe lună")}
    add_state(ids, filters, [(cm, "site_state"), (pm, "site_state")])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 7. Facturare progresivă (modulul de devize)
def build_billing():
    ids = Ids("billing")
    f, filters = project_filters(ids, with_stage=False)
    BILLING = "construction.site.billing.report"
    WS = "construction.work.statement"
    MENU_WS = "construction_site_work_statement.menu_construction_work_statement"
    bm = matching({f["project"]: ("project_id", "many2one"), f["manager"]: ("project_id.user_id", "many2one"),
                   f["partner"]: ("partner_id", "many2one")})
    wm = matching({f["project"]: ("project_id", "many2one"), f["manager"]: ("project_id.user_id", "many2one"),
                   f["partner"]: ("partner_id", "many2one")})
    dash = Sheet(ids, "Facturare", [250, 170, 170, 170, 170, 170])
    data = Data(ids)
    menus = {}
    for m in ("deviz_contracted_company", "executed_cumulated_company", "invoiced_company",
              "executed_not_invoiced_company", "remaining_to_execute_company"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("exec_txt", '=TEXT(IFERROR({executed_cumulated_company}/{deviz_contracted_company};0);"0%")&" din contract"', None)
    data.add("inv_txt", '=TEXT(IFERROR({invoiced_company}/{executed_cumulated_company};0);"0%")&" din executat"', None)
    r = data.refs
    dash.title("Facturare progresivă", "Deviz contractat → executat (situații de lucrări) → facturat. "
               "Sume în moneda companiei.", menu_link(MENU_WS))
    dash.cards([
        scorecard("Contractat (deviz)", r["deviz_contracted_company"], "grey"),
        scorecard("Executat", r["executed_cumulated_company"], "blue", r["exec_txt"]),
        scorecard("Executat nefacturat", r["executed_not_invoiced_company"], "amber", r["inv_txt"]),
    ], menus, MENU_WS)
    dash.section("Progres pe șantier", menu_link(MENU_WS))
    dash.cell(f"A{dash.row + 1}", "=PIVOT(2;12)")
    dash.row += 16
    dash.section("Situații de lucrări", menu_link(MENU_WS))
    dash.charts([
        (odoo_chart("odoo_bar", "Situații pe stare", WS, "__count", ["state"], wm,
                    [["state", "!=", "cancel"]]), MENU_WS),
        (odoo_chart("odoo_bar", "Executat nefacturat pe șantier", BILLING, "executed_not_invoiced_company",
                    ["project_id"], bm, [["executed_not_invoiced_company", ">", 0]], order="DESC"), MENU_WS),
    ], menus, height=280)
    dash.section("Ultimele situații de lucrări", menu_link(MENU_WS))
    columns = [("name", "Situație", None), ("project_id", "Șantier", None), ("date_to", "Până la", None),
               ("state", "Stare", None), ("amount_period", "Valoare perioadă", NUM),
               ("amount_cumulated", "Valoare cumulată", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";"{lbl}")', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns] for i in range(1, 9)])
    dash.spacer(30)
    measures = ["deviz_contracted_company", "executed_cumulated_company", "invoiced_company",
                "executed_not_invoiced_company", "remaining_to_execute_company"]
    pivots = {"1": pivot("1", BILLING, measures, bm, name="Totaluri"),
              "2": pivot("2", BILLING, list(zip(measures, (
                  "Contractat", "Executat", "Facturat", "Executat nefacturat", "Rest de executat"))),
                  bm, rows=["project_id"], sort="executed_not_invoiced_company", name="Pe șantier")}
    lists = {"1": odoo_list("1", WS, [c for c, _, _ in columns], wm, [["state", "!=", "cancel"]],
                            [("date_to", False), ("id", False)], name="Situații")}
    add_state(ids, filters, [(bm, "project_id.site_state"), (wm, "project_id.site_state")],
              ["execution", "warranty"])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 8. Aprovizionare materiale
def build_materials():
    ids = Ids("materials")
    f, filters = project_filters(ids, with_stage=False)
    f["categ"] = ids()
    filters.append(rel(f["categ"], "Categorie material", "product.category"))
    mm = {**project_matching(f, stage=False), **matching({f["categ"]: ("product_categ_id", "many2one")})}
    dash = Sheet(ids, "Materiale", [200, 220, 110, 110, 110, 70, 140, 140])
    data = Data(ids)
    menus = {}
    for m in ("planned_value", "ordered_value", "to_order_value", "to_receive_value", "received_value"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("ordered_txt", '=TEXT(IFERROR({ordered_value}/{planned_value};0);"0%")&" comandat"', None)
    data.add("received_txt", '=TEXT(IFERROR({received_value}/{planned_value};0);"0%")&" recepționat"', None)
    data.add("late", '=IFERROR(PIVOT.VALUE(3;"__count";"is_late";"true");0)', NUM, "Întârziate")
    data.add("late_txt", '={late}&" materiale întârziate"', None)
    st_top, st_last = data.block(
        ["Stare", "Necomandat", "Comandat parțial", "De recepționat", "Recepționat"],
        [["Valoare planificată"] + [f'=IFERROR(PIVOT.VALUE(2;"planned_value";"status";"{k}");0)'
                                    for k in ("0_not_ordered", "1_partial", "2_to_receive", "3_received")]])
    r = data.refs
    dash.title("Aprovizionare materiale", "Materialele planificate pe task-uri: ce e de comandat și de "
               "recepționat. Valori la costul unitar planificat.", menu_link(MENU_MATERIAL))
    dash.cards([
        scorecard("Valoare planificată", r["planned_value"], "grey", r["ordered_txt"]),
        scorecard("De comandat", r["to_order_value"], "red", r["late_txt"]),
        scorecard("De recepționat", r["to_receive_value"], "amber", r["received_txt"]),
    ], menus, MENU_MATERIAL)
    dash.section("Stare aprovizionare", menu_link(MENU_MATERIAL))
    dash.charts([
        (bar("Valoare pe stare", [(f"Date!{col(i + 1)}{st_top}:{col(i + 1)}{st_last}", c)
                                  for i, c in enumerate((RED, AMBER, BLUE, GREEN))], f"Date!A{st_last}",
             legend="bottom"), MENU_MATERIAL),
        (odoo_chart("odoo_bar", "De recepționat pe șantier", MATERIAL, "to_receive_value", ["project_id"], mm,
                    [["to_receive_value", ">", 0]], order="DESC"), MENU_MATERIAL),
    ], menus, height=300)
    dash.section("Materiale întârziate", menu_link(MENU_MATERIAL),
                 "Data de necesar a trecut și cantitatea recepționată e sub cea planificată.")
    columns = [("project_id", "Șantier", None), ("product_id", "Material", None),
               ("planned_date", "Necesar la", None), ("planned_qty", "Planificat", DEC),
               ("received_qty", "Recepționat", DEC), ("uom_id", "UM", None),
               ("to_receive_value", "De recepționat", NUM), ("status", "Stare", None)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";"{lbl}")', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 11)])
    for text, fill, color in (("Necomandat", "#FDE2E1", "#B42318"), ("parțial", "#FEF3C7", "#92400E"),
                              ("De recepționat", "#DBEAFE", "#1E40AF")):
        dash.cf(f"H{first}:H{last}", {"type": "CellIsRule", "operator": "containsText", "values": [text],
                                      "style": {"fillColor": fill, "textColor": color, "bold": True}})
    dash.spacer(30)
    measures = ["planned_value", "ordered_value", "to_order_value", "to_receive_value", "received_value"]
    pivots = {"1": pivot("1", MATERIAL, measures, mm, name="Totaluri"),
              "2": pivot("2", MATERIAL, ["planned_value"], mm, rows=["status"], name="Pe stare"),
              "3": pivot("3", MATERIAL, ["__count"], mm, rows=["is_late"], name="Întârziate")}
    lists = {"1": odoo_list("1", MATERIAL, [c for c, _, _ in columns], mm, [["is_late", "=", True]],
                            [("planned_date", True)], name="Întârziate")}
    add_state(ids, filters, [(mm, "site_state")], ["execution"])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 9-11. Manoperă, utilaje, transport
RESOURCES = {
    "employee": dict(model="project.task.employee", resource="employee_id", label="angajat",
                     title="Manoperă", unit="ore", planned="planned_hours", effective="effective_hours",
                     group=("hr_department_id", "Departament", "hr.department"),
                     menu="construction_site_employee.project_task_employee_report_menu"),
    "equipment": dict(model="project.task.equipment", resource="equipment_id", label="utilaj",
                      title="Utilaje", unit="ore", planned="planned_hours", effective="effective_hours",
                      group=None, menu="construction_site_equipment.project_task_equipment_report_menu"),
    "transport": dict(model="project.task.transport", resource="transport_id", label="vehicul",
                      title="Transport", unit="km", planned="planned_kms", effective="effective_kms",
                      group=None, menu="construction_site_transport.project_task_transport_report_menu"),
}


def build_resource(key):
    cfg = RESOURCES[key]
    ids = Ids(key)
    f, filters = project_filters(ids, with_stage=False)
    spec = {f["project"]: ("project_id", "many2one"), f["manager"]: ("project_id.user_id", "many2one"),
            f["partner"]: ("project_id.partner_id", "many2one")}
    if cfg["group"]:
        f["group"] = ids()
        filters.append(rel(f["group"], cfg["group"][1], cfg["group"][2]))
        spec[f["group"]] = (cfg["group"][0], "many2one")
    rm = matching(spec)
    unit, res = cfg["unit"], cfg["resource"]
    dash = Sheet(ids, cfg["title"], [280, 150, 150, 130, 150, 150])
    data = Data(ids)
    menus = {}
    data.add("planned", f'=PIVOT.VALUE(1;"{cfg["planned"]}")', NUM)
    data.add("effective", f'=PIVOT.VALUE(1;"{cfg["effective"]}")', NUM)
    data.add("planned_cost", '=ABS(PIVOT.VALUE(1;"planned_cost_company"))')
    data.add("effective_cost", '=ABS(PIVOT.VALUE(1;"effective_cost_company"))')
    data.add("use", "=IFERROR({effective}/{planned};0)", PCT)
    data.add("use_txt", '="efectiv față de planificat"', None)
    data.add("planned_txt", f'="planificat: "&TEXT({{planned}};"#,##0")&" {unit}"', None)
    top, last = data.block(
        [cfg["title"], f"Planificat ({unit})", f"Efectiv ({unit})"],
        [[f'=IFERROR(PIVOT.HEADER(2;"#{res}";{i});"")',
          f'=IFERROR(PIVOT.VALUE(2;"{cfg["planned"]}";"#{res}";{i});0)',
          f'=IFERROR(PIVOT.VALUE(2;"{cfg["effective"]}";"#{res}";{i});0)'] for i in range(1, 11)])
    r = data.refs
    dash.title(cfg["title"], f"{unit.capitalize()} și cost, planificat față de efectiv, pe {cfg['label']} "
               "și șantier. Costuri în moneda companiei.", menu_link(cfg["menu"]))
    dash.cards([
        scorecard(f"{unit.capitalize()} efective", r["effective"], "blue", r["planned_txt"]),
        scorecard("Grad de utilizare", r["use"], "grey", r["use_txt"]),
        scorecard("Cost efectiv", r["effective_cost"], "red", r["planned_cost"], "difference",
                  "față de planificat", BAD_UP),
    ], menus, cfg["menu"])
    dash.section(f"Top 10: {unit} planificate față de efective", menu_link(cfg["menu"]))
    dash.charts([(bar(f"Pe {cfg['label']}", [(f"Date!B{top}:B{last}", SLATE),
                                             (f"Date!C{top}:C{last}", BLUE)],
                      f"Date!A{top + 1}:A{last}"), cfg["menu"])], menus, height=320)
    second = [(odoo_chart("odoo_bar", f"{unit.capitalize()} efective pe șantier", cfg["model"],
                          cfg["effective"], ["project_id"], rm, order="DESC"), cfg["menu"])]
    if cfg["group"]:
        second.insert(0, (odoo_chart("odoo_pie", f"{unit.capitalize()} efective pe "
                                     f"{cfg['group'][1].lower()}", cfg["model"], cfg["effective"],
                                     [cfg["group"][0]], rm, legend="right"), cfg["menu"]))
    dash.section("Unde s-a lucrat", menu_link(cfg["menu"]))
    dash.charts(second, menus, height=300)
    dash.section(f"Detaliu pe {cfg['label']}", menu_link(cfg["menu"]),
                 "Diferența pozitivă înseamnă depășire față de planificat.")
    header = [(cfg["title"], "head"), (f"Planificat ({unit})", "head_r"), (f"Efectiv ({unit})", "head_r"),
              ("Diferență", "head_r"), ("Cost planificat", "head_r"), ("Cost efectiv", "head_r")]
    rows = []
    for i in range(1, 11):
        name = f'PIVOT.HEADER(2;"#{res}";{i})'

        def value(measure, i=i, absolute=False):
            v = f'PIVOT.VALUE(2;"{measure}";"#{res}";{i})'
            return f"ABS({v})" if absolute else v

        def guard(expr, name=name):
            return f'=IFERROR(IF({name}="";"";{expr});"")'

        rows.append([
            (f'=IFERROR({name};"")', None),
            (guard(value(cfg["planned"])), NUM),
            (guard(value(cfg["effective"])), NUM),
            (guard(f'{value(cfg["effective"])}-{value(cfg["planned"])}'), NUM),
            (guard(value("planned_cost_company", absolute=True)), NUM),
            (guard(value("effective_cost_company", absolute=True)), NUM),
        ])
    first, last_row = dash.table(header, rows)
    dash.cf(f"D{first}:D{last_row}", {"type": "CellIsRule", "operator": "isGreaterThan", "values": ["0"],
                                      "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(30)
    measures = [cfg["planned"], cfg["effective"], "planned_cost_company", "effective_cost_company"]
    pivots = {"1": pivot("1", cfg["model"], measures, rm, name="Totaluri"),
              "2": pivot("2", cfg["model"], measures, rm, rows=[res], sort=cfg["effective"],
                         name=f"Pe {cfg['label']}")}
    add_state(ids, filters, [(rm, "project_id.site_state")], ["execution", "warranty"])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 12. Planificare resurse
def build_planning():
    ids = Ids("planning")
    PLAN = "construction.resource.planning"
    MENU = "construction_site_planning.construction_site_menu_planning_overview"
    f, filters = project_filters(ids, with_stage=False)
    f["period"] = ids()
    filters = [date_filter(f["period"])] + filters
    pm = matching({f["period"]: ("date_start", "datetime"), f["project"]: ("project_id", "many2one"),
                   f["manager"]: ("project_id.user_id", "many2one"),
                   f["partner"]: ("project_id.partner_id", "many2one")})
    dash = Sheet(ids, "Planificare", [280, 160, 160, 160, 160, 180])
    data = Data(ids)
    menus = {}
    data.add("hours", '=PIVOT.VALUE(1;"planned_hours")')
    for key, label in (("employee", "Manoperă"), ("equipment", "Utilaje"), ("transport", "Transport")):
        data.add(key, f'=IFERROR(PIVOT.VALUE(2;"planned_hours";"resource_type";"{key}");0)', NUM, label)
    data.add("emp_txt", '="ore planificate"', None)
    r = data.refs
    dash.title("Planificare resurse", "Ore planificate în timp, pe tip de resursă și șantier. "
               "Alegeți perioada din filtrul „Perioadă”.", menu_link(MENU))
    dash.cards([
        scorecard("Manoperă", r["employee"], "blue", r["emp_txt"]),
        scorecard("Utilaje", r["equipment"], "amber", r["emp_txt"]),
        scorecard("Transport", r["transport"], "green", r["emp_txt"]),
    ], menus, MENU)
    dash.section("Încărcare pe săptămâni", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Ore planificate pe săptămână și tip de resursă", PLAN, "planned_hours",
                             ["date_start:week", "resource_type"], pm, [["date_start", "!=", False]],
                             legend="top", stacked=True), MENU)],
                menus, height=320)
    dash.section("Pe șantier", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Ore planificate pe șantier", PLAN, "planned_hours",
                             ["project_id", "resource_type"], pm, legend="top", stacked=True), MENU)],
                menus, height=300)
    dash.spacer(30)
    pivots = {"1": pivot("1", PLAN, ["planned_hours"], pm, name="Totaluri"),
              "2": pivot("2", PLAN, ["planned_hours"], pm, rows=["resource_type"], name="Pe tip")}
    add_state(ids, filters, [(pm, "project_id.site_state")], ["execution"])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 13. Șantiere închise (istoric)
def build_closed():
    ids = Ids("closed")
    f, filters = project_filters(ids, with_stage=False)
    pm = project_matching(f, stage=False)
    closed = [["site_state", "=", "closed"]]
    dash = Sheet(ids, "Închise", [260, 150, 120, 150, 140, 140, 140])
    data = Data(ids)
    menus = {}
    data.add("count", '=PIVOT.VALUE(1;"__count")', NUM)
    for m in ("earned_value", "cost", "margin", "planned_margin", "contract_value"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("count_txt", '="valoare contracte: "&TEXT({contract_value};"#,##0")', None)
    data.add("margin_txt", '="marjă "&TEXT(IFERROR({margin}/{earned_value};0);"0.0%")', None)
    top, last = data.block(
        ["Șantier", "Marjă planificată", "Marjă finală"],
        [[f'=IFERROR(PIVOT.HEADER(2;"#project_id";{i});"")',
          f'=IFERROR(PIVOT.VALUE(2;"planned_margin";"#project_id";{i});0)',
          f'=IFERROR(PIVOT.VALUE(2;"margin";"#project_id";{i});0)'] for i in range(1, 11)])
    r = data.refs
    dash.title("Șantiere închise", "Rezultatul final al șantierelor terminate: marja obținută față de cea "
               "planificată. Sume în moneda companiei.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Șantiere închise", r["count"], "grey", r["count_txt"]),
        scorecard("Cost total", r["cost"], "red"),
        scorecard("Marjă finală", r["margin"], "green", r["margin_txt"]),
    ], menus, MENU_PORTFOLIO)
    dash.section("Marja finală față de plan", menu_link(MENU_PORTFOLIO), "Cele mai mari 10 șantiere închise.")
    dash.charts([(bar("Pe șantier", [(f"Date!B{top}:B{last}", SLATE), (f"Date!C{top}:C{last}", GREEN)],
                      f"Date!A{top + 1}:A{last}"), MENU_PORTFOLIO)], menus, height=320)
    dash.section("Rezultat pe șantier", menu_link(MENU_PORTFOLIO),
                 "Diferența negativă înseamnă marjă finală sub plan.")
    columns = [("project_id", "Șantier", None), ("partner_id", "Client", None),
               ("closing_date", "Recepție", None), ("earned_value", "Valoare realizată", NUM),
               ("planned_margin", "Marjă planificată", NUM), ("margin", "Marjă finală", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";"{lbl}")', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    header.append(("Diferență", "head_r"))
    rows = []
    for i in range(1, 16):
        cells = [(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
        rr = dash.row + 1 + i  # rândul (1-based) al acestei linii, după antet
        cells.append((f'=IF(A{rr}="";"";F{rr}-E{rr})', NUM))
        rows.append(cells)
    first, last_row = dash.table(header, rows)
    dash.cf(f"G{first}:G{last_row}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                                      "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(30)
    measures = ["earned_value", "cost", "margin", "planned_margin", "contract_value", "__count"]
    pivots = {"1": pivot("1", PORTFOLIO, measures, pm, domain=closed, name="Totaluri"),
              "2": pivot("2", PORTFOLIO, ["earned_value", "planned_margin", "margin"], pm, rows=["project_id"],
                         domain=closed, sort="earned_value", name="Pe șantier")}
    lists = {"1": odoo_list("1", PORTFOLIO, [c for c, _, _ in columns], pm,
                            closed, [("earned_value", False)], name="Închise")}
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 14. Șantiere în garanție (modulul de închidere)
def build_warranty():
    ids = Ids("warranty")
    f, filters = project_filters(ids, with_stage=False)
    pm = project_matching(f, stage=False)
    in_warranty = [["site_state", "=", "warranty"]]
    dash = Sheet(ids, "Garanție", [220, 160, 110, 150, 100, 170, 190])
    data = Data(ids)
    menus = {}
    data.add("count", '=PIVOT.VALUE(1;"__count")', NUM)
    data.add("warranty_cost", '=PIVOT.VALUE(1;"warranty_cost")')
    data.add("guarantee_balance", '=PIVOT.VALUE(1;"guarantee_balance")')
    data.add("expiring", '=IFERROR(PIVOT.VALUE(2;"__count";"warranty_expiring";"true");0)', NUM)
    data.add("expiring_txt", '={expiring}&" expiră în 90 de zile"', None)
    data.add("cost_txt", '="pe "&{count}&" șantiere"', None)
    data.add("guarantee_txt", '="rețineri de garanție active"', None)
    r = data.refs
    dash.title("Șantiere în garanție", "Șantierele recepționate, aflate în perioada de garanție: cât costă "
               "garanția și când expiră.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Șantiere în garanție", r["count"], "amber", r["expiring_txt"]),
        scorecard("Cost după recepție", r["warranty_cost"], "red", r["cost_txt"]),
        scorecard("Rețineri de recuperat", r["guarantee_balance"], "blue", r["guarantee_txt"]),
    ], menus, MENU_PORTFOLIO)
    dash.section("Garanții în ordinea expirării", menu_link(MENU_PORTFOLIO),
                 "Roșu: sub 30 de zile; chihlimbar: sub 90 de zile.")
    columns = [("project_id", "Șantier", None), ("partner_id", "Client", None),
               ("closing_date", "Recepție", None), ("warranty_end_date", "Sfârșit garanție", None),
               ("warranty_days_left", "Zile rămase", NUM), ("warranty_cost", "Cost după recepție", NUM),
               ("guarantee_balance", "Rețineri de recuperat", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";"{lbl}")', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 13)])
    dash.cf(f"E{first}:E{last}", {"type": "CellIsRule", "operator": "isBetween", "values": ["0", "29"],
                                  "style": {"fillColor": "#FDE2E1", "textColor": "#B42318", "bold": True}})
    dash.cf(f"E{first}:E{last}", {"type": "CellIsRule", "operator": "isBetween", "values": ["30", "90"],
                                  "style": {"fillColor": "#FEF3C7", "textColor": "#92400E", "bold": True}})
    dash.section("Cost și expirări", menu_link(MENU_PORTFOLIO))
    dash.charts([
        (odoo_chart("odoo_bar", "Cost după recepție pe șantier", PORTFOLIO, "warranty_cost", ["project_id"], pm,
                    in_warranty, order="DESC"), MENU_PORTFOLIO),
        (odoo_chart("odoo_bar", "Garanții care expiră, pe luni", PORTFOLIO, "__count",
                    ["warranty_end_date:month"], pm, in_warranty), MENU_PORTFOLIO),
    ], menus, height=300)
    dash.spacer(30)
    pivots = {"1": pivot("1", PORTFOLIO, ["__count", "warranty_cost", "guarantee_balance"], pm,
                         domain=in_warranty, name="Totaluri"),
              "2": pivot("2", PORTFOLIO, ["__count"], pm, rows=["warranty_expiring"], domain=in_warranty,
                         name="Expiră")}
    lists = {"1": odoo_list("1", PORTFOLIO, [c for c, _, _ in columns], pm, in_warranty,
                            [("warranty_end_date", True)], name="În garanție")}
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 15. Intervenții după recepție (șantierul devenit proiect Field Service)
def build_interventions():
    ids = Ids("fsm")
    INTER = "construction.site.intervention.report"
    MENU = "construction_site_dashboard_fsm.construction_site_intervention_report_menu"
    f, filters = project_filters(ids, with_stage=False)
    f["period"], f["billing"] = ids(), ids()
    filters = [date_filter(f["period"], "this_year")] + filters + [
        {"id": f["billing"], "type": "selection", "label": "Facturare", "resModel": INTER,
         "selectionField": "billing"}]
    im = {**project_matching(f, stage=False), **matching({f["period"]: ("date", "date")}),
          f["billing"]: {"chain": "billing", "type": "selection"}}
    dash = Sheet(ids, "Intervenții", [130, 300, 230, 130, 70, 120, 120])
    data = Data(ids)
    menus = {}
    data.add("count", '=PIVOT.VALUE(1;"__count")', NUM)
    data.add("hours", '=PIVOT.VALUE(1;"hours")', DEC)
    data.add("cost", '=PIVOT.VALUE(1;"cost")')
    data.add("warranty_cost", '=IFERROR(PIVOT.VALUE(2;"cost";"billing";"warranty");0)')
    data.add("revenue", '=PIVOT.VALUE(1;"revenue")')
    data.add("billable_cost", '={cost}-{warranty_cost}')
    data.add("hours_txt", '=TEXT({hours};"#,##0")&" ore lucrate"', None)
    data.add("warranty_txt", '=TEXT(IFERROR({warranty_cost}/{cost};0);"0%")&" din costul intervențiilor"', None)
    data.add("revenue_txt", '="marjă "&TEXT({revenue}-{billable_cost};"#,##0")', None)
    r = data.refs
    dash.title("Intervenții după recepție", "Task-urile Field Service ale șantierelor recepționate. "
               "„În garanție” = bifa Under Warranty a intervenției.", menu_link(MENU))
    dash.cards([
        scorecard("Intervenții", r["count"], "blue", r["hours_txt"]),
        scorecard("Cost în garanție", r["warranty_cost"], "red", r["warranty_txt"]),
        scorecard("Facturat", r["revenue"], "green", r["revenue_txt"]),
    ], menus, MENU)
    dash.section("Intervenții pe lună", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Număr de intervenții", INTER, "__count",
                             ["date:month", "billing"], im, legend="top", stacked=True), MENU)],
                menus, height=300)
    dash.section("Cost pe șantier", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Cost intervenții", INTER, "cost", ["project_id", "billing"],
                             im, legend="top", stacked=True), MENU)], menus, height=300)
    dash.section("Ultimele intervenții", menu_link(MENU))
    columns = [("date", "Data", None), ("task_id", "Intervenție", None), ("project_id", "Șantier", None),
               ("billing", "Facturare", None), ("hours", "Ore", DEC), ("cost", "Cost", NUM),
               ("revenue", "Facturat", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";"{lbl}")', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 11)])
    for text, fill, color in (("garanție", "#FEF3C7", "#92400E"), ("Facturabilă", "#DCFCE7", "#166534")):
        dash.cf(f"D{first}:D{last}", {"type": "CellIsRule", "operator": "containsText", "values": [text],
                                      "style": {"fillColor": fill, "textColor": color, "bold": True}})
    dash.spacer(30)
    add_state(ids, filters, [(im, "site_state")])
    pivots = {"1": pivot("1", INTER, ["__count", "hours", "cost", "revenue", "margin"], im, name="Totaluri"),
              "2": pivot("2", INTER, ["cost"], im, rows=["billing"], name="Pe facturare")}
    lists = {"1": odoo_list("1", INTER, [c for c, _, _ in columns], im, order=[("date", False)],
                            name="Intervenții")}
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
OUTPUTS = {
    "construction_site_dashboard/data/files/portfolio_dashboard.json": build_portfolio,
    "construction_site_dashboard/data/files/product_profitability_dashboard.json": build_product,
    "construction_site_dashboard/data/files/company_pl_dashboard.json": build_pl,
    "construction_site_dashboard/data/files/site_sheet_dashboard.json": build_site_sheet,
    "construction_site_dashboard/data/files/costs_dashboard.json": build_costs,
    "construction_site_dashboard/data/files/cash_dashboard.json": build_cash,
    "construction_site_dashboard/data/files/materials_dashboard.json": build_materials,
    "construction_site_dashboard_work_statement/data/files/billing_dashboard.json": build_billing,
    "construction_site_dashboard_employee/data/files/employee_dashboard.json": lambda: build_resource("employee"),
    "construction_site_dashboard_equipment/data/files/equipment_dashboard.json": lambda: build_resource("equipment"),
    "construction_site_dashboard_transport/data/files/transport_dashboard.json": lambda: build_resource("transport"),
    "construction_site_dashboard_planning/data/files/planning_dashboard.json": build_planning,
    "construction_site_dashboard/data/files/closed_sites_dashboard.json": build_closed,
    "construction_site_dashboard_closing/data/files/warranty_dashboard.json": build_warranty,
    "construction_site_dashboard_fsm/data/files/interventions_dashboard.json": build_interventions,
}

if __name__ == "__main__":
    for path, builder in OUTPUTS.items():
        full = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            json.dump(builder(), fh, ensure_ascii=False, indent=1)
        print("scris", path)
