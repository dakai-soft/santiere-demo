"""Generate the construction site dashboard JSON files (Odoo style: centred, airy).

Run (from the repository root):
    python3 construction_site_dashboard/tools/gen_dashboards.py .

Each dashboard: centred content (~1100 px wide), at most 3 cards per row,
sections with an underlined title, one wide chart or two per row.

The texts are in English and translatable: Odoo extracts the `=_t("...")`
formulas, the markdown link labels, the chart titles, the scorecard baseline
descriptions and the global filter labels of `*_dashboard.json` files into the
module's `.pot`, and the web client translates them at runtime
(`dynamicTranslate`, namespace = the dashboard's module). The Romanian wording
lives in each module's `i18n/ro.po`.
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
    """Stable identifiers: the same regeneration produces the same JSON."""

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


def t(text):
    """Translatable text: a `=_t("...")` formula (plain text cells are not translated)."""
    if not isinstance(text, str) or text.startswith("=") or not text:
        return text
    assert '"' not in text, text
    return f'=_t("{text}")'


# ---------------------------------------------------------------------------
class Sheet:
    def __init__(self, ids, name, widths, visible=True):
        self.ids = ids
        if visible and sum(widths) != WIDTH:
            # the content is centred only when the sheet has exactly the width of the charts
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
        self.row = 0  # current row (0-based)

    # cells -----------------------------------------------------------------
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

    # layout blocks ---------------------------------------------------------
    def spacer(self, px=16):
        self.size(self.row, px)
        self.row += 1

    def title(self, text, hint=None, link=None):
        self.size(self.row, 44)
        self.cell(f"A{self.row + 1}", f"[{text}]({link})" if link else t(text), "title")
        self.row += 1
        if hint:
            self.size(self.row, 26)
            self.cell(f"A{self.row + 1}", t(hint), "hint")
            self.row += 1
        self.spacer(10)

    def section(self, text, link=None, hint=None):
        self.spacer(18)
        self.size(self.row, 40)
        self.cell(f"A{self.row + 1}", f"[{text}]({link})" if link else t(text), "section")
        self.border(f"A{self.row + 1}:{col(len(self.widths) - 1)}{self.row + 1}")
        self.row += 1
        if hint:
            self.size(self.row, 24)
            self.cell(f"A{self.row + 1}", t(hint), "hint")
            self.row += 1
        self.spacer(10)

    def _place(self, data, x, width, height, menu, menus):
        fid = self.ids()
        data["chartId"] = fid
        self.data["figures"].append({
            "id": fid, "width": width, "height": height, "tag": "chart", "data": data,
            "offset": {"x": x, "y": 0}, "col": 0, "row": self.row,
        })
        if menu and menu not in VIEW_LINKS:
            menus[fid] = menu

    def _reserve(self, height):
        self.size(self.row, height)
        self.row += 1

    def cards(self, cards, menus, menu=None):
        """At most 3 cards per row, spread over the whole width."""
        for start in range(0, len(cards), 3):
            chunk = cards[start:start + 3]
            width = (WIDTH - GAP * (len(chunk) - 1)) // len(chunk)
            for i, card in enumerate(chunk):
                self._place(card, i * (width + GAP), width, 112, menu, menus)
            self._reserve(112)
            self.spacer(GAP)

    def charts(self, charts, menus, height=320):
        """One chart over the whole width or two side by side. charts = [(data, menu)]."""
        width = (WIDTH - GAP * (len(charts) - 1)) // len(charts)
        for i, (data, menu) in enumerate(charts):
            self._place(data, i * (width + GAP), width, height, menu, menus)
        self._reserve(height)

    def table(self, header, rows, styles=None):
        """header: [(text, style)], rows: [[(content, fmt)]]; returns the (first, last) 1-based row."""
        self.size(self.row, 34)
        for i, (text, style) in enumerate(header):
            self.cell(f"{col(i)}{self.row + 1}", t(text), style)
        self.border(f"A{self.row + 1}:{col(len(header) - 1)}{self.row + 1}")
        self.row += 1
        first = self.row + 1
        for r in rows:
            self.size(self.row, 30)
            for i, (content, fmt) in enumerate(r):
                self.cell(f"{col(i)}{self.row + 1}", t(content), "cell" if i else "bold", fmt)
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
    """series: [(range, color)]; the first row of each range is the series title."""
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
    """`field` or (`field`, "displayed label")."""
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
    """Link to a menu; the reports taken out of the menu (VIEW_LINKS) open their pivot."""
    if xmlid in VIEW_LINKS:
        model, name = VIEW_LINKS[xmlid]
        view = {"name": name, "viewType": "pivot",
                "action": {"modelName": model, "views": [[False, "pivot"]], "domain": [], "context": {}}}
        return "odoo://view/" + json.dumps(view, ensure_ascii=False)
    return f"odoo://ir_menu_xml_id/{xmlid}"


class Data:
    """Hidden sheet with the values used by the cards and charts."""

    def __init__(self, ids):
        self.sheet = Sheet(ids, "Data", [260, 140, 140, 140, 140, 140], visible=False)
        self.row = 0
        self.refs = {}

    def add(self, key, formula, fmt=NUM, label=None):
        self.row += 1
        self.sheet.cell(f"A{self.row}", label or key)
        self.sheet.cell(f"B{self.row}", formula.format(**self.local()), fmt=fmt)
        self.refs[key] = f"Data!B{self.row}"
        return self.refs[key]

    def local(self):
        return {k: v.replace("Data!", "") for k, v in self.refs.items()}

    def block(self, header, rows):
        """Table with the series titles on the first row; returns (header row, last row)."""
        self.row += 2
        top = self.row
        for i, h in enumerate(header):
            self.sheet.cell(f"{col(i)}{top}", t(h))
        for r in rows:
            self.row += 1
            for i, v in enumerate(r):
                self.sheet.cell(f"{col(i)}{self.row}", t(v.format(**self.local())) if isinstance(v, str) else v,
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
    f = {"id": fid, "type": "date", "label": "Period"}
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
COST_PRODUCT = "project.task.cost.product.report"
MENU_PORTFOLIO = M + "construction_site_portfolio_report_menu"
MENU_PRODUCT = M + "construction_site_product_profitability_report_menu"
MENU_CASH = M + "construction_site_cash_report_menu"
MENU_MATERIAL = M + "construction_site_material_report_menu"
MENU_COST_PRODUCT = "construction_site.project_task_cost_product_report_menu"
# reports taken out of the menu (duplicates of the original reports): the links open the model
VIEW_LINKS = {
    MENU_PORTFOLIO: (PORTFOLIO, "Construction Site Portfolio"),
    MENU_PRODUCT: (PRODUCT, "Profitability by Contract Line"),
    MENU_CASH: (CASH, "Construction Site Cash Flow"),
    MENU_MATERIAL: (MATERIAL, "Material Supply"),
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CATEGORIES = (("Labour", "employee"), ("Equipment", "equipment"), ("Transport", "transport"),
              ("Subcontracting", "subcontracting"), ("Materials", "material"))
YEAR = 'IFERROR(YEAR(INDEX(ODOO.FILTER.VALUE("Period");1;1));YEAR(TODAY()))'


def add_state(ids, filters, targets, default=None):
    """The "Site Status" global filter (execution / warranty / closed).

    targets: [(fieldMatching, chain)] — "site_state" on the reports with the mixin,
    "project_id.site_state" on the models linked to a project.
    """
    fid = ids()
    flt = {"id": fid, "type": "selection", "label": "Site Status",
           "resModel": PORTFOLIO, "selectionField": "site_state"}
    if default:
        flt["defaultValue"] = {"operator": "in", "selectionValues": default}
    filters.append(flt)
    for target, chain in targets:
        target[fid] = {"chain": chain, "type": "selection"}
    return fid


def project_filters(ids, with_stage=True):
    f = {"project": ids(), "manager": ids(), "partner": ids()}
    filters = [rel(f["project"], "Construction Site", "project.project"),
               rel(f["manager"], "Project Manager", "res.users"),
               rel(f["partner"], "Customer", "res.partner")]
    if with_stage:
        f["stage"] = ids()
        filters.append(rel(f["stage"], "Project Stage", "project.project.stage"))
    return f, filters


def project_matching(f, prefix="", stage=True):
    spec = {f["project"]: (f"{prefix}project_id" if prefix else "project_id", "many2one"),
            f["manager"]: (f"{prefix}user_id" if prefix else "user_id", "many2one"),
            f["partner"]: (f"{prefix}partner_id" if prefix else "partner_id", "many2one")}
    if stage and "stage" in f:
        spec[f["stage"]] = (f"{prefix}stage_id" if prefix else "stage_id", "many2one")
    return matching(spec)


# ===========================================================================
# 1. Construction site portfolio
def build_portfolio():
    ids = Ids("portfolio")
    f, filters = project_filters(ids)
    pm = project_matching(f)
    dash = Sheet(ids, "Portfolio", [230, 150, 130, 90, 130, 110, 260])
    data = Data(ids)
    menus = {}
    for m in ("contract_value", "earned_value", "cost", "budget_at_progress", "forecast_margin",
              "planned_margin", "invoiced", "paid"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("progress_txt", '=_t("progress")&" "&TEXT(IFERROR({earned_value}/{contract_value};0);"0%")', None)
    data.add("budget_txt", '=TEXT(IFERROR({cost}/{budget_at_progress};0);"0%")&" "&_t("of the budget for progress")', None)
    risk_top, risk_last = data.block(
        ["Level", "Risk", "Warning", "On Track"],
        [["Construction Sites"] + [f'=IFERROR(PIVOT.VALUE(2;"__count";"risk_level";"{k}");0)'
                         for k in ("2_risk", "1_warning", "0_ok")]])
    r = data.refs

    dash.title("Construction Site Portfolio", "Amounts in company currency. Progress = executed / contracted "
               "(or invoiced / planned revenue without estimates).", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Contract Value", r["contract_value"], "blue", r["progress_txt"]),
        scorecard("Actual Cost", r["cost"], "red", r["budget_txt"]),
        scorecard("Forecast Margin at Completion", r["forecast_margin"], "green", r["planned_margin"],
                  "difference", "vs. plan"),
    ], menus, MENU_PORTFOLIO)
    dash.section("Where the Problems Are", menu_link(MENU_PORTFOLIO))
    dash.charts([
        (bar("Construction Sites by Risk Level",
             [(f"Data!B{risk_top}:B{risk_last}", RED), (f"Data!C{risk_top}:C{risk_last}", AMBER),
              (f"Data!D{risk_top}:D{risk_last}", GREEN)], f"Data!A{risk_last}", legend="bottom"),
         MENU_PORTFOLIO),
        (odoo_chart("odoo_bar", "Forecast Margin at Completion by Construction Site", PORTFOLIO, "forecast_margin",
                    ["project_id"], pm, order="ASC"), MENU_PORTFOLIO),
    ], menus)
    dash.section("Construction Sites — Ranked by Risk", menu_link(MENU_PORTFOLIO),
                 "The first 12 construction sites, those at risk first. The reason explains the ranking.")
    columns = [("project_id", "Construction Site", None), ("user_id", "Manager", None),
               ("contract_value", "Contract", NUM), ("progress", "Progress", PCT),
               ("forecast_margin", "Forecast Margin", NUM), ("risk_level", "Risk", None),
               ("risk_reason", "Reason", None)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";_t("{lbl}"))', "head_r" if fmt else "head")
              for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 13)])
    for text, fill, color in (("Risk", "#FDE2E1", "#B42318"), ("Warning", "#FEF3C7", "#92400E"),
                              ("On Track", "#DCFCE7", "#166534")):
        dash.cf(f"F{first}:F{last}", {"type": "CellIsRule", "operator": "containsText", "values": [t(text)],
                                      "style": {"fillColor": fill, "textColor": color, "bold": True}})
    dash.cf(f"E{first}:E{last}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                                  "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(30)

    measures = ["contract_value", "earned_value", "cost", "budget_at_progress", "forecast_margin",
                "planned_margin", "invoiced", "paid"]
    pivots = {"1": pivot("1", PORTFOLIO, measures, pm, name="Totals"),
              "2": pivot("2", PORTFOLIO, ["__count"], pm, rows=["risk_level"], name="Risk")}
    lists = {"1": odoo_list("1", PORTFOLIO, [c for c, _, _ in columns], pm,
                            order=[("risk_level", False), ("cost_overrun", False)], name="Construction Sites")}
    add_state(ids, filters, [(pm, "site_state")], ["execution"])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 2. Profitability by parent product
def build_product():
    """Profitability of the products used in tasks: the revenue of the main task split over
    the cost lines by planned cost."""
    ids = Ids("product")
    f, filters = project_filters(ids, with_stage=False)
    f["period"], f["type"], f["parent"], f["categ"], f["product"] = ids(), ids(), ids(), ids(), ids()
    filters = [date_filter(f["period"])] + filters + [
        {"id": f["type"], "type": "selection", "label": "Cost Type", "resModel": COST_PRODUCT,
         "selectionField": "cost_type"},
        rel(f["parent"], "Parent Category", "product.category"),
        rel(f["categ"], "Product Category", "product.category"),
        rel(f["product"], "Product", "product.product")]
    pm = {**project_matching(f, stage=False), **matching({
        f["period"]: ("date", "date"), f["parent"]: ("product_parent_categ_id", "many2one"),
        f["categ"]: ("product_categ_id", "many2one"), f["product"]: ("product_id", "many2one")}),
        f["type"]: {"chain": "cost_type", "type": "selection"}}
    dash = Sheet(ids, "Products", [250, 140, 140, 140, 140, 150, 140])
    data = Data(ids)
    menus = {}
    for m in ("planned_revenue", "revenue", "planned_cost", "effective_cost", "planned_margin", "margin"):
        data.add(m, f'=PIVOT.VALUE(3;"{m}")')
    data.add("planned_margin_txt", '=_t("planned margin")&" "&TEXT(IFERROR({planned_margin}/{planned_revenue};0);"0.0%")', None)
    data.add("done_txt", '=_t("actual")&" "&TEXT(IFERROR({effective_cost}/{planned_cost};0);"0%")&" "&_t("of planned")', None)
    data.add("margin_txt", '=_t("of invoiced")&" "&TEXT(IFERROR({margin}/{revenue};0);"0.0%")', None)
    parent = '"#product_categ_id"'
    top, last = data.block(
        ["Category of Products", "Planned Margin", "Actual Margin"],
        [[f'=IFERROR(PIVOT.HEADER(4;{parent};{i});"")',
          f'=IFERROR(PIVOT.VALUE(4;"planned_margin";{parent};{i});0)',
          f'=IFERROR(PIVOT.VALUE(4;"margin";{parent};{i});0)'] for i in range(1, 11)])
    r = data.refs

    dash.title("Profitability by Product and Category", "Products used in tasks. The revenue of the main task is split over "
               "its cost lines by planned cost. Amounts in company currency.",
               menu_link(MENU_COST_PRODUCT))
    dash.cards([
        scorecard("Contract Value", r["planned_revenue"], "blue", r["planned_margin_txt"]),
        scorecard("Actual Cost", r["effective_cost"], "amber", r["done_txt"]),
        scorecard("Actual Margin (invoiced − cost)", r["margin"], "green", r["margin_txt"]),
    ], menus, MENU_COST_PRODUCT)

    dash.section("By Product Category", menu_link(MENU_COST_PRODUCT),
                 "Categories of the products used in tasks, highest actual cost first. "
                 "Equipment, transport and anything without a product are in “By Cost Type”.")
    header = [("Category of Products", "head"), ("Contract", "head_r"), ("Planned Cost", "head_r"),
              ("Actual Cost", "head_r"), ("Invoiced", "head_r"), ("Actual Margin", "head_r"),
              ("Margin %", "head_r")]
    rows = []
    for i in range(1, 11):
        name = f'PIVOT.HEADER(4;{parent};{i})'

        def v(measure, i=i):
            return f'PIVOT.VALUE(4;"{measure}";{parent};{i})'

        def guard(expr, name=name):
            return f'=IFERROR(IF({name}="";"";{expr});"")'

        rows.append([(f'=IFERROR({name};"")', None),
                     (guard(v("planned_revenue")), NUM), (guard(v("planned_cost")), NUM),
                     (guard(v("effective_cost")), NUM), (guard(v("revenue")), NUM),
                     (guard(v("margin")), NUM),
                     (guard(f'IFERROR({v("margin")}/{v("revenue")};0)'), PCT)])
    first, last_row = dash.table(header, rows)
    for column in ("F", "G"):
        dash.cf(f"{column}{first}:{column}{last_row}", {
            "type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
            "style": {"textColor": "#B42318", "bold": True}})
    dash.cf(f"D{first}:D{last_row}", {"type": "DataBarRule", "color": 13299967,
                                      "rangeValues": f"D{first}:D{last_row}"})
    dash.spacer(GAP)
    dash.charts([(bar("Planned and Actual Margin by Product Category",
                      [(f"Data!B{top}:B{last}", SLATE), (f"Data!C{top}:C{last}", GREEN)],
                      f"Data!A{top + 1}:A{last}"), MENU_COST_PRODUCT)], menus, height=320)

    dash.section("By Cost Type", menu_link(MENU_COST_PRODUCT),
                 "The resource reports combined: materials, labour, equipment, transport, "
                 "subcontracting, other costs (vendor bills per task).")
    ctype = '"#cost_type"'
    rows = []
    for i in range(1, 9):
        name = f'PIVOT.HEADER(5;{ctype};{i})'

        def v(measure, i=i):
            return f'PIVOT.VALUE(5;"{measure}";{ctype};{i})'

        def guard(expr, name=name):
            return f'=IFERROR(IF({name}="";"";{expr});"")'

        rows.append([(f'=IFERROR({name};"")', None), (guard(v("planned_revenue")), NUM),
                     (guard(v("planned_cost")), NUM), (guard(v("effective_cost")), NUM),
                     (guard(v("revenue")), NUM), (guard(v("margin")), NUM),
                     (guard(f'IFERROR({v("margin")}/{v("revenue")};0)'), PCT)])
    first, last_row = dash.table([("Cost Type", "head"), ("Contract", "head_r"), ("Planned Cost", "head_r"),
                                  ("Actual Cost", "head_r"), ("Invoiced", "head_r"),
                                  ("Actual Margin", "head_r"), ("Margin %", "head_r")], rows)
    for column in ("F", "G"):
        dash.cf(f"{column}{first}:{column}{last_row}", {
            "type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
            "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(GAP)
    dash.charts([
        (odoo_chart("odoo_bar", "Actual Margin by Cost Type", COST_PRODUCT, "margin", ["cost_type"], pm,
                    order="DESC"), MENU_COST_PRODUCT),
        (odoo_chart("odoo_bar", "Products with the Highest Planned Margin", COST_PRODUCT, "planned_margin",
                    ["product_id"], pm, [["product_id", "!=", False]], order="DESC"), MENU_COST_PRODUCT),
    ], menus, height=300)
    dash.section("Subcontracting", menu_link(MENU_COST_PRODUCT),
                 "The subcontractor comes from the purchase order of the subcontracting line.")
    subcontracting = [["cost_type", "=", "subcontracting"]]
    dash.charts([
        (odoo_chart("odoo_bar", "Planned Cost by Subcontractor", COST_PRODUCT, "planned_cost", ["vendor_id"],
                    pm, subcontracting, order="DESC"), MENU_COST_PRODUCT),
        (odoo_chart("odoo_bar", "Actual Cost by Subcontractor", COST_PRODUCT, "effective_cost", ["vendor_id"],
                    pm, subcontracting, order="DESC"), MENU_COST_PRODUCT),
    ], menus, height=300)
    dash.cell(f"A{dash.row + 1}", "=PIVOT(7;20)")
    dash.row += 23
    dash.section("Project → Product Category", menu_link(MENU_COST_PRODUCT),
                 "Clicking a value opens the cost lines.")
    dash.cell(f"A{dash.row + 1}", "=PIVOT(2;30)")
    dash.row += 33
    dash.section("Project → Task → Product Category", menu_link(MENU_COST_PRODUCT))
    dash.cell(f"A{dash.row + 1}", "=PIVOT(6;40)")
    dash.row += 43
    dash.section("Product Category → Product", menu_link(MENU_COST_PRODUCT))
    dash.cell(f"A{dash.row + 1}", "=PIVOT(1;30)")
    dash.row += 34

    measures = [("planned_revenue", "Contract"), ("planned_cost", "Planned Cost"),
                ("effective_cost", "Actual Cost"), ("revenue", "Invoiced"), ("margin", "Actual Margin")]
    with_categ = [["product_categ_id", "!=", False]]
    pivots = {
        "1": pivot("1", COST_PRODUCT, measures, pm, rows=["product_categ_id", "product_id"], domain=with_categ,
                   sort="effective_cost", name="Product Category → Product"),
        "2": pivot("2", COST_PRODUCT, measures, pm, rows=["project_id", "product_categ_id"], domain=with_categ,
                   sort="effective_cost", name="Project → Product Category"),
        "3": pivot("3", COST_PRODUCT, ["planned_revenue", "revenue", "planned_cost", "effective_cost",
                                       "planned_margin", "margin"], pm, name="Totals"),
        "4": pivot("4", COST_PRODUCT, ["planned_revenue", "revenue", "planned_cost", "effective_cost",
                                       "planned_margin", "margin"], pm,
                   rows=["product_categ_id"], domain=with_categ, sort="effective_cost",
                   name="By Category of Products"),
        "5": pivot("5", COST_PRODUCT, ["planned_revenue", "revenue", "planned_cost", "effective_cost", "margin"],
                   pm, rows=["cost_type"], sort="effective_cost", name="By Cost Type"),
        "6": pivot("6", COST_PRODUCT, measures, pm, rows=["project_id", "task_id", "product_categ_id"],
                   domain=with_categ, sort="effective_cost", name="Project → Task → Product Category"),
        "7": pivot("7", COST_PRODUCT, measures, pm, rows=["vendor_id", "product_categ_id"],
                   domain=subcontracting, sort="planned_cost", name="Subcontractor → Product Category"),
    }
    add_state(ids, filters, [(pm, "project_id.site_state")])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 3. Company P&L
PL_ROWS = [
    ("Operating Revenue", ["income"], -1, False),
    ("Other Income", ["income_other"], -1, False),
    ("Total Revenue", "=R1+R2", None, True),
    ("Cost of Sales", ["expense_direct_cost"], 1, False),
    ("Gross Margin", "=R3-R4", None, True),
    ("Operating Expenses", ["expense"], 1, False),
    ("Depreciation", ["expense_depreciation"], 1, False),
    ("Total Expenses", "=R4+R6+R7", None, True),
    ("Net Profit", "=R3-R8", None, True),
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
    data.add("year", f"={YEAR}", None, "Year")
    # monthly, for the chart
    top = data.row + 2
    data.sheet.cell(f"A{top}", t("Month"))
    for i, (label, *_rest) in enumerate((PL_ROWS[2], PL_ROWS[7], PL_ROWS[8])):
        data.sheet.cell(f"{col(i + 1)}{top}", t(label))
    for mth in range(12):
        rr = top + 1 + mth
        period_ref = f'{mth + 1}&"/"&$B$1'
        data.sheet.cell(f"A{rr}", t(MONTHS[mth]))
        income = (_balance(["income"], -1, period_ref)[1:] + "+"
                  + _balance(["income_other"], -1, period_ref)[1:])
        costs = "+".join(_balance([a], 1, period_ref)[1:]
                         for a in ("expense_direct_cost", "expense", "expense_depreciation"))
        data.sheet.cell(f"B{rr}", f"={income}", fmt=NUM)
        data.sheet.cell(f"C{rr}", f"={costs}", fmt=NUM)
        data.sheet.cell(f"D{rr}", f"=B{rr}-C{rr}", fmt=NUM)
    data.row = top + 12

    dash.title("Profit and Loss — Company", "Account balances by account type, from the chart of accounts "
               "of the company. The year is chosen in the “Period” filter.")
    # Tabelul trimestrial
    quarters = [f'"Q{q}/"&{data.refs["year"].replace("Data!", "Data!$")}' for q in range(1, 5)]
    year_ref = data.refs["year"].replace("Data!", "Data!$")
    header = [("Indicator", "head")] + [(f"Q{q}", "head_r") for q in range(1, 5)] + [
        ("Year Total", "head_r"), ("Previous Year", "head_r"), ("Variation", "head_r")]
    cards_row = dash.row
    dash.row += 2  # room for the cards
    dash.spacer(GAP)
    dash.section("Monthly Trend")
    chart_row = dash.row
    dash.row += 1
    dash.section("Profit and Loss Account")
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

    # The cards and the chart, placed now that the table rows are known
    pl = "'P&L'!"
    data.row += 1
    data.sheet.cell(f"A{data.row}", "Net Margin")
    data.sheet.cell(f"B{data.row}", f'=_t("net margin")&" "&TEXT(IFERROR({pl}F{row_no["R9"]}/{pl}F{row_no["R3"]};0);"0.0%")')
    margin_txt = f"Data!B{data.row}"
    end_row = dash.row
    dash.row = cards_row
    dash.cards([
        scorecard("Revenue This Year", f"{pl}F{row_no['R3']}", "blue", f"{pl}G{row_no['R3']}",
                  "difference", "vs. previous year"),
        scorecard("Expenses This Year", f"{pl}F{row_no['R8']}", "red", f"{pl}G{row_no['R8']}",
                  "difference", "vs. previous year", BAD_UP),
        scorecard("Net Profit", f"{pl}F{row_no['R9']}", "green", margin_txt),
    ], menus, "account.menu_action_move_out_invoice_type")
    dash.row = chart_row
    dash.charts([(line("Revenue, Expenses and Net Profit by Month",
                       [(f"Data!B{top}:B{top + 12}", BLUE), (f"Data!C{top}:C{top + 12}", RED),
                        (f"Data!D{top}:D{top + 12}", GREEN)], f"Data!A{top + 1}:A{top + 12}"),
                  "account.menu_action_move_out_invoice_type")], menus, height=300)
    dash.row = end_row
    return spreadsheet([dash, data.sheet], None, None, filters, menus)


# ===========================================================================
# 4. Construction site sheet
def build_site_sheet():
    ids = Ids("site")
    f, filters = project_filters(ids)
    pm = project_matching(f)
    dash = Sheet(ids, "Site Sheet", [300, 160, 160, 160, 160, 160])
    data = Data(ids)
    menus = {}
    measures = ["contract_value", "earned_value", "invoiced", "paid", "cost", "budget_at_progress",
                "forecast_margin", "planned_margin"]
    for m in measures:
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("progress", "=IFERROR({earned_value}/{contract_value};0)", PCT)
    data.add("progress_txt", '=_t("of contract:")&" "&TEXT({progress};"0%")', None)
    data.add("budget_txt", '=TEXT(IFERROR({cost}/{budget_at_progress};0);"0%")&" "&_t("of the budget for progress")', None)
    flow_top, flow_last = data.block(
        ["Stage", "Contract", "Actual", "Invoiced", "Collected"],
        [["Value", "={contract_value}", "={earned_value}", "={invoiced}", "={paid}"]])
    cat_top, cat_last = data.block(
        ["Category", "Planned", "Actual"],
        [[label, f'=PIVOT.VALUE(1;"{key}_planned_cost")', f'=PIVOT.VALUE(1;"{key}_cost")']
         for label, key in CATEGORIES])
    r = data.refs

    dash.title("Construction Site Sheet", "Choose the construction site in the “Construction Site” filter. Without a filter, the sheet shows "
               "the total of all construction sites.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Earned Value", r["earned_value"], "blue", r["progress_txt"]),
        scorecard("Actual Cost", r["cost"], "red", r["budget_txt"]),
        scorecard("Forecast Margin at Completion", r["forecast_margin"], "green", r["planned_margin"],
                  "difference", "vs. plan"),
    ], menus, MENU_PORTFOLIO)
    dash.section("From Contract to Collection")
    dash.charts([
        (bar("Contract, Earned, Invoiced, Collected",
             [(f"Data!{col(i + 1)}{flow_top}:{col(i + 1)}{flow_last}", c)
              for i, c in enumerate((SLATE, BLUE, AMBER, GREEN))], f"Data!A{flow_last}"), MENU_PORTFOLIO),
        (bar("Budget by Category: Planned vs. Actual",
             [(f"Data!B{cat_top}:B{cat_last}", SLATE), (f"Data!C{cat_top}:C{cat_last}", RED)],
             f"Data!A{cat_top + 1}:A{cat_last}"), MENU_PORTFOLIO),
    ], menus)
    dash.section("Contract Products", menu_link(MENU_PRODUCT),
                 "One row per main task; largest values first.")
    columns = [("product_id", "Parent Product", None), ("contract_value", "Contract", NUM),
               ("progress", "Progress", PCT), ("cost", "Actual Cost", NUM),
               ("margin", "Actual Margin", NUM), ("forecast_margin", "Forecast Margin", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";_t("{lbl}"))', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 11)])
    dash.cf(f"C{first}:C{last}", {"type": "DataBarRule", "color": 13299967, "rangeValues": f"C{first}:C{last}"})
    dash.cf(f"F{first}:F{last}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                                  "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(30)
    pivots = {"1": pivot("1", PORTFOLIO, measures + [f"{k}_cost" for _, k in CATEGORIES]
                         + [f"{k}_planned_cost" for _, k in CATEGORIES], pm, name="Construction Site")}
    lists = {"1": odoo_list("1", PRODUCT, [c for c, _, _ in columns], pm,
                            order=[("contract_value", False)], name="Products")}
    add_state(ids, filters, [(pm, "site_state")])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 5. Costs by category
def build_costs():
    ids = Ids("costs")
    f, filters = project_filters(ids)
    f["period"] = ids()
    filters = [date_filter(f["period"])] + filters
    pm = project_matching(f)
    cash_m = {**project_matching(f, stage=False), **matching({f["period"]: ("date", "date")}),
              f["stage"]: {"chain": "project_id.stage_id", "type": "many2one"}}
    dash = Sheet(ids, "Costs", [250, 170, 170, 170, 170, 170])
    data = Data(ids)
    menus = {}
    for m in ("planned_cost", "cost", "estimated_cost", "budget_at_progress"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("used_txt", '=TEXT(IFERROR({cost}/{planned_cost};0);"0%")&" "&_t("of the total budget")', None)
    cat_top, cat_last = data.block(
        ["Category", "Planned", "Actual"],
        [[label, f'=PIVOT.VALUE(1;"{k}_planned_cost")', f'=PIVOT.VALUE(1;"{k}_cost")'] for label, k in CATEGORIES])
    r = data.refs
    dash.title("Costs by Category", "Labour, equipment, transport, subcontracting and materials: "
               "planned vs. actual. Amounts in company currency.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Planned Cost", r["planned_cost"], "grey"),
        scorecard("Actual Cost", r["cost"], "red", r["used_txt"]),
        scorecard("Estimated Cost at Completion", r["estimated_cost"], "amber", r["planned_cost"], "difference",
                  "vs. planned", BAD_UP),
    ], menus, MENU_PORTFOLIO)
    dash.section("Planned vs. Actual")
    dash.charts([(bar("By Category", [(f"Data!B{cat_top}:B{cat_last}", SLATE),
                                       (f"Data!C{cat_top}:C{cat_last}", RED)],
                      f"Data!A{cat_top + 1}:A{cat_last}"), MENU_PORTFOLIO)], menus, height=300)
    dash.section("Actual Cost by Month", menu_link(MENU_CASH),
                 "From the accounting entries of the projects (timesheets, equipment, vendor bills).")
    dash.charts([(odoo_chart("odoo_bar", "Actual Cost by Month and Category", CASH, "actual_out",
                             ["date:month", "category"], cash_m, [["actual_out", ">", 0]],
                             legend="top", stacked=True), MENU_CASH)], menus, height=320)
    dash.section("Actual Cost by Construction Site and Category", menu_link(MENU_PORTFOLIO))
    dash.cell(f"A{dash.row + 1}", "=PIVOT(2;20)")
    dash.row += 24
    pivots = {
        "1": pivot("1", PORTFOLIO, ["planned_cost", "cost", "estimated_cost", "budget_at_progress"]
                   + [f"{k}_cost" for _, k in CATEGORIES] + [f"{k}_planned_cost" for _, k in CATEGORIES],
                   pm, name="Totals"),
        "2": pivot("2", PORTFOLIO, [f"{k}_cost" for _, k in CATEGORIES], pm, rows=["project_id"],
                   sort="employee_cost", name="By Construction Site"),
    }
    add_state(ids, filters, [(pm, "site_state"), (cash_m, "site_state")], ["execution", "warranty"])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 6. Construction site cash flow
def build_cash():
    ids = Ids("cash")
    f, filters = project_filters(ids, with_stage=False)
    f["period"] = ids()
    filters = [date_filter(f["period"], "this_year")] + filters
    cm = {**project_matching(f, stage=False), **matching({f["period"]: ("date", "date")})}
    dash = Sheet(ids, "Cash", [250, 170, 170, 170, 170, 170])
    data = Data(ids)
    menus = {}
    data.sheet.cell("A1", "Year")
    data.sheet.cell("B1", f"={YEAR}")
    data.row = 1
    data.refs["year"] = "Data!B1"
    for m in ("invoiced_in", "paid_in", "actual_out", "planned_out"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("paid_txt", '=TEXT(IFERROR({paid_in}/{invoiced_in};0);"0%")&" "&_t("of invoiced")', None)
    data.add("net", "={paid_in}-{actual_out}")
    # S-curve: cumulated over the months of the year
    top = data.row + 2
    for i, h in enumerate(["Month", "Planned Cost", "Actual Cost", "Invoiced", "Collected"]):
        data.sheet.cell(f"{col(i)}{top}", t(h))
    for mth in range(12):
        rr = top + 1 + mth
        key = f"DATE($B$1;{mth + 1};1)"
        data.sheet.cell(f"A{rr}", t(MONTHS[mth]))
        for i, m in enumerate(("planned_out", "actual_out", "invoiced_in", "paid_in")):
            c = col(i + 1)
            prev = f"+{c}{rr - 1}" if mth else ""
            data.sheet.cell(f"{c}{rr}", f'=IFERROR(PIVOT.VALUE(2;"{m}";"date:month";{key});0){prev}', fmt=NUM)
    last = top + 12
    r = data.refs
    dash.title("Construction Site Cash Flow", "Invoiced and collected (without VAT) vs. costs, in company currency. "
               "The year is chosen in the “Period” filter.", menu_link(MENU_CASH))
    dash.cards([
        scorecard("Invoiced", r["invoiced_in"], "blue"),
        scorecard("Collected", r["paid_in"], "green", r["paid_txt"]),
        scorecard("Actual Cost", r["actual_out"], "red", r["planned_out"], "difference",
                  "vs. planned", BAD_UP),
    ], menus, MENU_CASH)
    dash.section("S-Curve — Cumulated since the Start of the Year", menu_link(MENU_CASH),
                 "When collections stay below the actual cost, the construction sites are financed with company money.")
    dash.charts([(line("Cumulated by Month",
                       [(f"Data!B{top}:B{last}", SLATE), (f"Data!C{top}:C{last}", RED),
                        (f"Data!D{top}:D{last}", AMBER), (f"Data!E{top}:E{last}", GREEN)],
                       f"Data!A{top + 1}:A{last}"), MENU_CASH)], menus, height=340)
    dash.section("Collections and Costs by Month", menu_link(MENU_CASH))
    dash.charts([
        (odoo_chart("odoo_bar", "Collected by Month", CASH, "paid_in", ["date:month"], cm,
                    [["paid_in", ">", 0]]), MENU_CASH),
        (odoo_chart("odoo_bar", "Actual Cost by Month", CASH, "actual_out", ["date:month"], cm,
                    [["actual_out", ">", 0]]), MENU_CASH),
    ], menus, height=280)
    dash.section("Invoiced Not Collected by Construction Site", menu_link(MENU_PORTFOLIO))
    pm = project_matching(f, stage=False)
    dash.charts([(odoo_chart("odoo_bar", "Invoiced Not Collected", PORTFOLIO, "unpaid", ["project_id"], pm,
                             [["unpaid", ">", 0]], order="DESC"), MENU_PORTFOLIO)], menus, height=280)
    dash.spacer(30)
    pivots = {"1": pivot("1", CASH, ["invoiced_in", "paid_in", "actual_out", "planned_out"], cm, name="Totals"),
              "2": pivot("2", CASH, ["planned_out", "actual_out", "invoiced_in", "paid_in"], cm,
                         rows=["date:month"], name="By Month")}
    add_state(ids, filters, [(cm, "site_state"), (pm, "site_state")])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 7. Progressive billing (estimates module)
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
    dash = Sheet(ids, "Billing", [250, 170, 170, 170, 170, 170])
    data = Data(ids)
    menus = {}
    for m in ("deviz_contracted_company", "executed_cumulated_company", "invoiced_company",
              "executed_not_invoiced_company", "remaining_to_execute_company"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("exec_txt", '=TEXT(IFERROR({executed_cumulated_company}/{deviz_contracted_company};0);"0%")&" "&_t("of contract")', None)
    data.add("inv_txt", '=TEXT(IFERROR({invoiced_company}/{executed_cumulated_company};0);"0%")&" "&_t("of executed")', None)
    r = data.refs
    dash.title("Progressive Billing", "Contracted estimate → executed (work statements) → invoiced. "
               "Amounts in company currency.", menu_link(MENU_WS))
    dash.cards([
        scorecard("Contracted (Estimate)", r["deviz_contracted_company"], "grey"),
        scorecard("Executed", r["executed_cumulated_company"], "blue", r["exec_txt"]),
        scorecard("Executed Not Invoiced", r["executed_not_invoiced_company"], "amber", r["inv_txt"]),
    ], menus, MENU_WS)
    dash.section("Progress by Construction Site", menu_link(MENU_WS))
    dash.cell(f"A{dash.row + 1}", "=PIVOT(2;12)")
    dash.row += 16
    dash.section("Work Statements", menu_link(MENU_WS))
    dash.charts([
        (odoo_chart("odoo_bar", "Work Statements by Status", WS, "__count", ["state"], wm,
                    [["state", "!=", "cancel"]]), MENU_WS),
        (odoo_chart("odoo_bar", "Executed Not Invoiced by Construction Site", BILLING, "executed_not_invoiced_company",
                    ["project_id"], bm, [["executed_not_invoiced_company", ">", 0]], order="DESC"), MENU_WS),
    ], menus, height=280)
    dash.section("Latest Work Statements", menu_link(MENU_WS))
    columns = [("name", "Statement", None), ("project_id", "Construction Site", None), ("date_to", "Up To", None),
               ("state", "Status", None), ("amount_period", "Period Value", NUM),
               ("amount_cumulated", "Cumulated Value", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";_t("{lbl}"))', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns] for i in range(1, 9)])
    dash.spacer(30)
    measures = ["deviz_contracted_company", "executed_cumulated_company", "invoiced_company",
                "executed_not_invoiced_company", "remaining_to_execute_company"]
    pivots = {"1": pivot("1", BILLING, measures, bm, name="Totals"),
              "2": pivot("2", BILLING, list(zip(measures, (
                  "Contracted", "Executed", "Invoiced", "Executed Not Invoiced", "Remaining to Execute"))),
                  bm, rows=["project_id"], sort="executed_not_invoiced_company", name="By Construction Site")}
    lists = {"1": odoo_list("1", WS, [c for c, _, _ in columns], wm, [["state", "!=", "cancel"]],
                            [("date_to", False), ("id", False)], name="Statements")}
    add_state(ids, filters, [(bm, "project_id.site_state"), (wm, "project_id.site_state")],
              ["execution", "warranty"])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 8. Material supply
def build_materials():
    ids = Ids("materials")
    f, filters = project_filters(ids, with_stage=False)
    f["categ"] = ids()
    filters.append(rel(f["categ"], "Material Category", "product.category"))
    mm = {**project_matching(f, stage=False), **matching({f["categ"]: ("product_categ_id", "many2one")})}
    dash = Sheet(ids, "Materials", [200, 220, 110, 110, 110, 70, 140, 140])
    data = Data(ids)
    menus = {}
    for m in ("planned_value", "ordered_value", "to_order_value", "to_receive_value", "received_value"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("ordered_txt", '=TEXT(IFERROR({ordered_value}/{planned_value};0);"0%")&" "&_t("ordered")', None)
    data.add("received_txt", '=TEXT(IFERROR({received_value}/{planned_value};0);"0%")&" "&_t("received")', None)
    data.add("late", '=IFERROR(PIVOT.VALUE(3;"__count";"is_late";"true");0)', NUM, "Late")
    data.add("late_txt", '={late}&" "&_t("late materials")', None)
    st_top, st_last = data.block(
        ["Status", "Not Ordered", "Partially Ordered", "To Receive", "Received"],
        [["Planned Value"] + [f'=IFERROR(PIVOT.VALUE(2;"planned_value";"status";"{k}");0)'
                                    for k in ("0_not_ordered", "1_partial", "2_to_receive", "3_received")]])
    r = data.refs
    dash.title("Material Supply", "Materials planned on tasks: what is to order and "
               "to receive. Values at planned unit cost.", menu_link(MENU_MATERIAL))
    dash.cards([
        scorecard("Planned Value", r["planned_value"], "grey", r["ordered_txt"]),
        scorecard("To Order", r["to_order_value"], "red", r["late_txt"]),
        scorecard("To Receive", r["to_receive_value"], "amber", r["received_txt"]),
    ], menus, MENU_MATERIAL)
    dash.section("Supply Status", menu_link(MENU_MATERIAL))
    dash.charts([
        (bar("Value by Status", [(f"Data!{col(i + 1)}{st_top}:{col(i + 1)}{st_last}", c)
                                  for i, c in enumerate((RED, AMBER, BLUE, GREEN))], f"Data!A{st_last}",
             legend="bottom"), MENU_MATERIAL),
        (odoo_chart("odoo_bar", "To Receive by Construction Site", MATERIAL, "to_receive_value", ["project_id"], mm,
                    [["to_receive_value", ">", 0]], order="DESC"), MENU_MATERIAL),
    ], menus, height=300)
    dash.section("Late Materials", menu_link(MENU_MATERIAL),
                 "The need date has passed and the received quantity is below the planned one.")
    columns = [("project_id", "Construction Site", None), ("product_id", "Material", None),
               ("planned_date", "Needed By", None), ("planned_qty", "Planned", DEC),
               ("received_qty", "Received", DEC), ("uom_id", "UoM", None),
               ("to_receive_value", "To Receive", NUM), ("status", "Status", None)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";_t("{lbl}"))', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 11)])
    for text, fill, color in (("Not Ordered", "#FDE2E1", "#B42318"), ("Partially Ordered", "#FEF3C7", "#92400E"),
                              ("To Receive", "#DBEAFE", "#1E40AF")):
        dash.cf(f"H{first}:H{last}", {"type": "CellIsRule", "operator": "containsText", "values": [t(text)],
                                      "style": {"fillColor": fill, "textColor": color, "bold": True}})
    dash.spacer(30)
    measures = ["planned_value", "ordered_value", "to_order_value", "to_receive_value", "received_value"]
    pivots = {"1": pivot("1", MATERIAL, measures, mm, name="Totals"),
              "2": pivot("2", MATERIAL, ["planned_value"], mm, rows=["status"], name="By Status"),
              "3": pivot("3", MATERIAL, ["__count"], mm, rows=["is_late"], name="Late")}
    lists = {"1": odoo_list("1", MATERIAL, [c for c, _, _ in columns], mm, [["is_late", "=", True]],
                            [("planned_date", True)], name="Late")}
    add_state(ids, filters, [(mm, "site_state")], ["execution"])
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 9-11. Labour, equipment, transport
RESOURCES = {
    "employee": dict(model="project.task.employee", resource="employee_id", label="Employee",
                     title="Labour", unit="hours", planned="planned_hours", effective="effective_hours",
                     group=("hr_department_id", "Department", "hr.department"),
                     menu="construction_site_employee.project_task_employee_report_menu"),
    "equipment": dict(model="project.task.equipment", resource="equipment_id", label="Equipment",
                      title="Equipment", unit="hours", planned="planned_hours", effective="effective_hours",
                      group=None, menu="construction_site_equipment.project_task_equipment_report_menu"),
    "transport": dict(model="project.task.transport", resource="transport_id", label="Vehicle",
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
    unit, res, label = cfg["unit"], cfg["resource"], cfg["label"]
    unit_title = unit.capitalize()
    dash = Sheet(ids, cfg["title"], [280, 150, 150, 130, 150, 150])
    data = Data(ids)
    menus = {}
    data.add("planned", f'=PIVOT.VALUE(1;"{cfg["planned"]}")', NUM)
    data.add("effective", f'=PIVOT.VALUE(1;"{cfg["effective"]}")', NUM)
    data.add("planned_cost", '=ABS(PIVOT.VALUE(1;"planned_cost_company"))')
    data.add("effective_cost", '=ABS(PIVOT.VALUE(1;"effective_cost_company"))')
    data.add("use", "=IFERROR({effective}/{planned};0)", PCT)
    data.add("use_txt", '=_t("effective vs. planned")', None)
    data.add("planned_txt", f'=_t("planned:")&" "&TEXT({{planned}};"#,##0")&" "&_t("{unit}")', None)
    top, last = data.block(
        [cfg["title"], f"Planned ({unit})", f"Effective ({unit})"],
        [[f'=IFERROR(PIVOT.HEADER(2;"#{res}";{i});"")',
          f'=IFERROR(PIVOT.VALUE(2;"{cfg["planned"]}";"#{res}";{i});0)',
          f'=IFERROR(PIVOT.VALUE(2;"{cfg["effective"]}";"#{res}";{i});0)'] for i in range(1, 11)])
    r = data.refs
    dash.title(cfg["title"], f"{unit_title} and cost, planned vs. effective, by {label.lower()} "
               "and construction site. Costs in company currency.", menu_link(cfg["menu"]))
    dash.cards([
        scorecard(f"Effective {unit_title}", r["effective"], "blue", r["planned_txt"]),
        scorecard("Utilisation Rate", r["use"], "grey", r["use_txt"]),
        scorecard("Effective Cost", r["effective_cost"], "red", r["planned_cost"], "difference",
                  "vs. planned", BAD_UP),
    ], menus, cfg["menu"])
    dash.section(f"Top 10: Planned vs. Effective {unit_title}", menu_link(cfg["menu"]))
    dash.charts([(bar(f"By {label}", [(f"Data!B{top}:B{last}", SLATE),
                                             (f"Data!C{top}:C{last}", BLUE)],
                      f"Data!A{top + 1}:A{last}"), cfg["menu"])], menus, height=320)
    second = [(odoo_chart("odoo_bar", f"Effective {unit_title} by Construction Site", cfg["model"],
                          cfg["effective"], ["project_id"], rm, order="DESC"), cfg["menu"])]
    if cfg["group"]:
        second.insert(0, (odoo_chart("odoo_pie", f"Effective {unit_title} by {cfg['group'][1]}",
                                     cfg["model"], cfg["effective"],
                                     [cfg["group"][0]], rm, legend="right"), cfg["menu"]))
    dash.section("Where the Work Was Done", menu_link(cfg["menu"]))
    dash.charts(second, menus, height=300)
    dash.section(f"Detail by {label}", menu_link(cfg["menu"]),
                 "A positive difference means an overrun vs. planned.")
    header = [(cfg["title"], "head"), (f"Planned ({unit})", "head_r"), (f"Effective ({unit})", "head_r"),
              ("Difference", "head_r"), ("Planned Cost", "head_r"), ("Effective Cost", "head_r")]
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
    pivots = {"1": pivot("1", cfg["model"], measures, rm, name="Totals"),
              "2": pivot("2", cfg["model"], measures, rm, rows=[res], sort=cfg["effective"],
                         name=f"By {label}")}
    add_state(ids, filters, [(rm, "project_id.site_state")], ["execution", "warranty"])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 12. Resource planning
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
    dash = Sheet(ids, "Planning", [280, 160, 160, 160, 160, 180])
    data = Data(ids)
    menus = {}
    data.add("hours", '=PIVOT.VALUE(1;"planned_hours")')
    for key, label in (("employee", "Labour"), ("equipment", "Equipment"), ("transport", "Transport")):
        data.add(key, f'=IFERROR(PIVOT.VALUE(2;"planned_hours";"resource_type";"{key}");0)', NUM, label)
    data.add("emp_txt", '=_t("planned hours")', None)
    r = data.refs
    dash.title("Resource Planning", "Planned hours over time, by resource type and construction site. "
               "Choose the period in the “Period” filter.", menu_link(MENU))
    dash.cards([
        scorecard("Labour", r["employee"], "blue", r["emp_txt"]),
        scorecard("Equipment", r["equipment"], "amber", r["emp_txt"]),
        scorecard("Transport", r["transport"], "green", r["emp_txt"]),
    ], menus, MENU)
    dash.section("Weekly Load", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Planned Hours by Week and Resource Type", PLAN, "planned_hours",
                             ["date_start:week", "resource_type"], pm, [["date_start", "!=", False]],
                             legend="top", stacked=True), MENU)],
                menus, height=320)
    dash.section("By Construction Site", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Planned Hours by Construction Site", PLAN, "planned_hours",
                             ["project_id", "resource_type"], pm, legend="top", stacked=True), MENU)],
                menus, height=300)
    dash.spacer(30)
    pivots = {"1": pivot("1", PLAN, ["planned_hours"], pm, name="Totals"),
              "2": pivot("2", PLAN, ["planned_hours"], pm, rows=["resource_type"], name="By Type")}
    add_state(ids, filters, [(pm, "project_id.site_state")], ["execution"])
    return spreadsheet([dash, data.sheet], pivots, None, filters, menus)


# ===========================================================================
# 13. Closed construction sites (history)
def build_closed():
    ids = Ids("closed")
    f, filters = project_filters(ids, with_stage=False)
    pm = project_matching(f, stage=False)
    closed = [["site_state", "=", "closed"]]
    dash = Sheet(ids, "Closed", [260, 150, 120, 150, 140, 140, 140])
    data = Data(ids)
    menus = {}
    data.add("count", '=PIVOT.VALUE(1;"__count")', NUM)
    for m in ("earned_value", "cost", "margin", "planned_margin", "contract_value"):
        data.add(m, f'=PIVOT.VALUE(1;"{m}")')
    data.add("count_txt", '=_t("contract value:")&" "&TEXT({contract_value};"#,##0")', None)
    data.add("margin_txt", '=_t("margin")&" "&TEXT(IFERROR({margin}/{earned_value};0);"0.0%")', None)
    top, last = data.block(
        ["Construction Site", "Planned Margin", "Final Margin"],
        [[f'=IFERROR(PIVOT.HEADER(2;"#project_id";{i});"")',
          f'=IFERROR(PIVOT.VALUE(2;"planned_margin";"#project_id";{i});0)',
          f'=IFERROR(PIVOT.VALUE(2;"margin";"#project_id";{i});0)'] for i in range(1, 11)])
    r = data.refs
    dash.title("Closed Construction Sites", "Final result of the finished construction sites: the margin achieved vs. the "
               "planned one. Amounts in company currency.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Closed Construction Sites", r["count"], "grey", r["count_txt"]),
        scorecard("Total Cost", r["cost"], "red"),
        scorecard("Final Margin", r["margin"], "green", r["margin_txt"]),
    ], menus, MENU_PORTFOLIO)
    dash.section("Final Margin vs. Plan", menu_link(MENU_PORTFOLIO), "The 10 largest closed construction sites.")
    dash.charts([(bar("By Construction Site", [(f"Data!B{top}:B{last}", SLATE), (f"Data!C{top}:C{last}", GREEN)],
                      f"Data!A{top + 1}:A{last}"), MENU_PORTFOLIO)], menus, height=320)
    dash.section("Result by Construction Site", menu_link(MENU_PORTFOLIO),
                 "A negative difference means a final margin below plan.")
    columns = [("project_id", "Construction Site", None), ("partner_id", "Customer", None),
               ("closing_date", "Acceptance", None), ("earned_value", "Earned Value", NUM),
               ("planned_margin", "Planned Margin", NUM), ("margin", "Final Margin", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";_t("{lbl}"))', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    header.append(("Difference", "head_r"))
    rows = []
    for i in range(1, 16):
        cells = [(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
        rr = dash.row + 1 + i  # (1-based) row of this line, after the header
        cells.append((f'=IF(A{rr}="";"";F{rr}-E{rr})', NUM))
        rows.append(cells)
    first, last_row = dash.table(header, rows)
    dash.cf(f"G{first}:G{last_row}", {"type": "CellIsRule", "operator": "isLessThan", "values": ["0"],
                                      "style": {"textColor": "#B42318", "bold": True}})
    dash.spacer(30)
    measures = ["earned_value", "cost", "margin", "planned_margin", "contract_value", "__count"]
    pivots = {"1": pivot("1", PORTFOLIO, measures, pm, domain=closed, name="Totals"),
              "2": pivot("2", PORTFOLIO, ["earned_value", "planned_margin", "margin"], pm, rows=["project_id"],
                         domain=closed, sort="earned_value", name="By Construction Site")}
    lists = {"1": odoo_list("1", PORTFOLIO, [c for c, _, _ in columns], pm,
                            closed, [("earned_value", False)], name="Closed")}
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 14. Construction sites under warranty (closing module)
def build_warranty():
    ids = Ids("warranty")
    f, filters = project_filters(ids, with_stage=False)
    pm = project_matching(f, stage=False)
    in_warranty = [["site_state", "=", "warranty"]]
    dash = Sheet(ids, "Warranty", [220, 160, 110, 150, 100, 170, 190])
    data = Data(ids)
    menus = {}
    data.add("count", '=PIVOT.VALUE(1;"__count")', NUM)
    data.add("warranty_cost", '=PIVOT.VALUE(1;"warranty_cost")')
    data.add("guarantee_balance", '=PIVOT.VALUE(1;"guarantee_balance")')
    data.add("expiring", '=IFERROR(PIVOT.VALUE(2;"__count";"warranty_expiring";"true");0)', NUM)
    data.add("expiring_txt", '=SUBSTITUTE(_t("%s expire within 90 days");"%s";{expiring})', None)
    data.add("cost_txt", '=SUBSTITUTE(_t("on %s construction sites");"%s";{count})', None)
    data.add("guarantee_txt", '=_t("active retention guarantees")', None)
    r = data.refs
    dash.title("Construction Sites under Warranty", "Accepted construction sites in their warranty period: what "
               "the warranty costs and when it expires.", menu_link(MENU_PORTFOLIO))
    dash.cards([
        scorecard("Construction Sites under Warranty", r["count"], "amber", r["expiring_txt"]),
        scorecard("Cost after Acceptance", r["warranty_cost"], "red", r["cost_txt"]),
        scorecard("Retentions to Recover", r["guarantee_balance"], "blue", r["guarantee_txt"]),
    ], menus, MENU_PORTFOLIO)
    dash.section("Warranties by Expiry Date", menu_link(MENU_PORTFOLIO),
                 "Red: under 30 days; amber: under 90 days.")
    columns = [("project_id", "Construction Site", None), ("partner_id", "Customer", None),
               ("closing_date", "Acceptance", None), ("warranty_end_date", "Warranty End", None),
               ("warranty_days_left", "Days Left", NUM), ("warranty_cost", "Cost after Acceptance", NUM),
               ("guarantee_balance", "Retentions to Recover", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";_t("{lbl}"))', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 13)])
    dash.cf(f"E{first}:E{last}", {"type": "CellIsRule", "operator": "isBetween", "values": ["0", "29"],
                                  "style": {"fillColor": "#FDE2E1", "textColor": "#B42318", "bold": True}})
    dash.cf(f"E{first}:E{last}", {"type": "CellIsRule", "operator": "isBetween", "values": ["30", "90"],
                                  "style": {"fillColor": "#FEF3C7", "textColor": "#92400E", "bold": True}})
    dash.section("Cost and Expiries", menu_link(MENU_PORTFOLIO))
    dash.charts([
        (odoo_chart("odoo_bar", "Cost after Acceptance by Construction Site", PORTFOLIO, "warranty_cost", ["project_id"], pm,
                    in_warranty, order="DESC"), MENU_PORTFOLIO),
        (odoo_chart("odoo_bar", "Expiring Warranties by Month", PORTFOLIO, "__count",
                    ["warranty_end_date:month"], pm, in_warranty), MENU_PORTFOLIO),
    ], menus, height=300)
    dash.spacer(30)
    pivots = {"1": pivot("1", PORTFOLIO, ["__count", "warranty_cost", "guarantee_balance"], pm,
                         domain=in_warranty, name="Totals"),
              "2": pivot("2", PORTFOLIO, ["__count"], pm, rows=["warranty_expiring"], domain=in_warranty,
                         name="Expiring")}
    lists = {"1": odoo_list("1", PORTFOLIO, [c for c, _, _ in columns], pm, in_warranty,
                            [("warranty_end_date", True)], name="Under Warranty")}
    return spreadsheet([dash, data.sheet], pivots, lists, filters, menus)


# ===========================================================================
# 15. Interventions after acceptance (the site turned Field Service project)
def build_interventions():
    ids = Ids("fsm")
    INTER = "construction.site.intervention.report"
    MENU = "construction_site_dashboard_fsm.construction_site_intervention_report_menu"
    f, filters = project_filters(ids, with_stage=False)
    f["period"], f["billing"] = ids(), ids()
    filters = [date_filter(f["period"], "this_year")] + filters + [
        {"id": f["billing"], "type": "selection", "label": "Billing", "resModel": INTER,
         "selectionField": "billing"}]
    im = {**project_matching(f, stage=False), **matching({f["period"]: ("date", "date")}),
          f["billing"]: {"chain": "billing", "type": "selection"}}
    dash = Sheet(ids, "Interventions", [130, 300, 230, 130, 70, 120, 120])
    data = Data(ids)
    menus = {}
    data.add("count", '=PIVOT.VALUE(1;"__count")', NUM)
    data.add("hours", '=PIVOT.VALUE(1;"hours")', DEC)
    data.add("cost", '=PIVOT.VALUE(1;"cost")')
    data.add("warranty_cost", '=IFERROR(PIVOT.VALUE(2;"cost";"billing";"warranty");0)')
    data.add("revenue", '=PIVOT.VALUE(1;"revenue")')
    data.add("billable_cost", '={cost}-{warranty_cost}')
    data.add("hours_txt", '=TEXT({hours};"#,##0")&" "&_t("hours worked")', None)
    data.add("warranty_txt", '=TEXT(IFERROR({warranty_cost}/{cost};0);"0%")&" "&_t("of the intervention cost")', None)
    # selection labels matched by the conditional formats, here so that they are extracted
    data.add("billing_warranty", t("Under Warranty"), None)
    data.add("billing_billable", t("Billable"), None)
    data.add("revenue_txt", '=_t("margin")&" "&TEXT({revenue}-{billable_cost};"#,##0")', None)
    r = data.refs
    dash.title("Interventions after Acceptance", "Field Service tasks of the accepted construction sites. "
               "“Under Warranty” = the Under Warranty checkbox of the intervention.", menu_link(MENU))
    dash.cards([
        scorecard("Interventions", r["count"], "blue", r["hours_txt"]),
        scorecard("Cost under Warranty", r["warranty_cost"], "red", r["warranty_txt"]),
        scorecard("Invoiced", r["revenue"], "green", r["revenue_txt"]),
    ], menus, MENU)
    dash.section("Interventions by Month", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Number of Interventions", INTER, "__count",
                             ["date:month", "billing"], im, legend="top", stacked=True), MENU)],
                menus, height=300)
    dash.section("Cost by Construction Site", menu_link(MENU))
    dash.charts([(odoo_chart("odoo_bar", "Intervention Cost", INTER, "cost", ["project_id", "billing"],
                             im, legend="top", stacked=True), MENU)], menus, height=300)
    dash.section("Latest Interventions", menu_link(MENU))
    columns = [("date", "Date", None), ("task_id", "Intervention", None), ("project_id", "Construction Site", None),
               ("billing", "Billing", None), ("hours", "Hours", DEC), ("cost", "Cost", NUM),
               ("revenue", "Invoiced", NUM)]
    header = [(f'=ODOO.LIST.HEADER(1;"{c}";_t("{lbl}"))', "head_r" if fmt else "head") for c, lbl, fmt in columns]
    first, last = dash.table(header, [[(f'=ODOO.LIST(1;{i};"{c}")', fmt) for c, _, fmt in columns]
                                      for i in range(1, 11)])
    for text, fill, color in (("Under Warranty", "#FEF3C7", "#92400E"), ("Billable", "#DCFCE7", "#166534")):
        dash.cf(f"D{first}:D{last}", {"type": "CellIsRule", "operator": "containsText", "values": [t(text)],
                                      "style": {"fillColor": fill, "textColor": color, "bold": True}})
    dash.spacer(30)
    add_state(ids, filters, [(im, "site_state")])
    pivots = {"1": pivot("1", INTER, ["__count", "hours", "cost", "revenue", "margin"], im, name="Totals"),
              "2": pivot("2", INTER, ["cost"], im, rows=["billing"], name="By Billing")}
    lists = {"1": odoo_list("1", INTER, [c for c, _, _ in columns], im, order=[("date", False)],
                            name="Interventions")}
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
        print("written", path)
