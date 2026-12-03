# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import models

# Category taxonomy reused as-is from ``project.cashflow.budget.line``
# (project_cash_flow + the construction_site resource bridges). The labels add
# the Romanian deviz resource markers (M / m / U / t) for the printed
# documents; the keys are exactly the budget line ``category`` selection.
# The labels are translated through the field selection (see
# ``_category_labels``), never read from this list directly.
CATEGORY_SELECTION = [
    ("material", "Materials (M)"),
    ("labor", "Labor (m)"),
    ("equipment", "Equipment (U)"),
    ("transport", "Transport (t)"),
    ("subcon", "Subcontracting"),
    ("other", "Other"),
]
CATEGORY_ORDER = [c[0] for c in CATEGORY_SELECTION]

# Budget line category -> (reverse m2o field on the budget line, source model).
# The reverse fields are contributed by the resource bridge modules and are
# accessed defensively, so a partial install simply falls back to the budget
# line data.
SOURCE_BY_CATEGORY = {
    "material": ("task_product_id", "project.task.product"),
    "labor": ("employee_id", "project.task.employee"),
    "equipment": ("equipment_id", "project.task.equipment"),
    "transport": ("transport_id", "project.task.transport"),
    "subcon": ("subcontracting_id", "project.task.subcontracting"),
}


class ConstructionResourceExtractor(models.AbstractModel):
    """Turn the planned ``project.cashflow.budget.line`` records of a set of
    tasks into the uniform rows shared by the deviz and the work statement.

    The budget lines (project_cash_flow) are the single source of truth for
    *what* belongs in the documents and for the planned amount / category.
    Quantities, unit of measure and executed quantities are enriched from the
    resource consumption line linked to each budget line (materials, labor,
    equipment, transport, subcontracting), so nothing is recomputed in
    parallel. Manual budget lines (e.g. category ``other``) are kept too, with
    a sensible fallback.

    A row is a dict with the keys::

        category, task_id, budget_line_id, source_model, source_res_id,
        name, product_id, uom_name, qty_planned, qty_executed, price_unit,
        amount_planned
    """

    _name = "construction.resource.extractor"
    _description = "Construction Resource Extractor"

    # ------------------------------------------------------------------
    # Per source-model accessors (quantity / uom / executed / unit price)
    # ------------------------------------------------------------------
    def _source_accessors(self, model_name):
        """Return the accessors for a resource consumption ``model_name`` or
        ``None`` when the model is not one of the known resource lines."""
        hours = self.env._("hours")
        accessors = {
            "project.task.product": {
                "name": lambda l: l.name or l.product_id.display_name,
                "product": lambda l: l.product_id,
                "uom": lambda l: l.uom_id.name or "",
                "qty_planned": lambda l: l.planned_qty,
                "qty_executed": self._material_executed_qty,
                "price_unit": self._material_price_unit,
                # Installation-time norm (minutes / material unit), used to
                # couple the labor (manoperă) to the material on one line.
                "norm": lambda l: getattr(l, "norm_time_unit", 0.0) or 0.0,
            },
            "project.task.employee": {
                "name": lambda l: (
                    l.employee_id.name or l.hr_department_id.name
                    or l.description or self.env._("Labor")
                ),
                "product": lambda l: False,
                "uom": lambda l: hours,
                "qty_planned": lambda l: l.planned_hours,
                "qty_executed": lambda l: l.effective_hours,
                # hourly_cost is an HR field; the document values the labor
                # for whoever draws it up.
                "price_unit": lambda l: abs(l.sudo().hourly_cost),
            },
            "project.task.equipment": {
                "name": lambda l: (
                    l.equipment_id.display_name or l.description or self.env._("Equipment")
                ),
                "product": lambda l: False,
                "uom": lambda l: hours,
                "qty_planned": lambda l: l.planned_hours,
                "qty_executed": lambda l: l.effective_hours,
                "price_unit": lambda l: abs(l.price_unit) or abs(l.hour_cost),
            },
            "project.task.transport": {
                "name": lambda l: (
                    l.transport_id.display_name or l.description or self.env._("Transport")
                ),
                "product": lambda l: False,
                "uom": lambda l: "km",
                "qty_planned": lambda l: l.planned_kms,
                "qty_executed": lambda l: l.effective_kms,
                "price_unit": lambda l: abs(l.price_unit) or abs(l.km_cost),
            },
            "project.task.subcontracting": {
                "name": lambda l: l.name or l.product_id.display_name,
                "product": lambda l: l.product_id,
                "uom": lambda l: (l.product_id.uom_id.name or ""),
                "qty_planned": lambda l: l.planned_qty,
                "qty_executed": lambda l: l.effective_qty,
                "price_unit": lambda l: abs(l.planned_cost_unit),
            },
        }
        return accessors.get(model_name)

    def _material_executed_qty(self, line):
        """Achieved material quantity, following the project invoice method
        (received / consumed) when available, else the received quantity."""
        try:
            return line.qtyAchieved()
        except Exception:  # pragma: no cover - defensive against config gaps
            return line.received_qty

    def _material_price_unit(self, line):
        price = abs(getattr(line, "price_unit", 0.0) or 0.0)
        if not price and line.product_id:
            price = abs(line.product_id.standard_price)
        return price

    # ------------------------------------------------------------------
    # Budget line resolution
    # ------------------------------------------------------------------
    def _resolve_source_line(self, budget_line):
        """Return the resource consumption line linked to ``budget_line`` via
        the reverse m2o contributed by the resource bridge, or an empty
        recordset when it cannot be resolved."""
        ref = SOURCE_BY_CATEGORY.get(budget_line.category)
        if not ref:
            return None
        field_name, _model = ref
        if field_name not in budget_line._fields:
            return None
        return getattr(budget_line, field_name, False) or None

    # ------------------------------------------------------------------
    # Extraction
    # ------------------------------------------------------------------
    def _extract_budget_rows(self, tasks):
        """Return the normalised rows for ``tasks`` (a ``project.task``
        recordset), driven by the planned expense budget lines and enriched
        from the linked resource lines. Ordered by task then by deviz
        category order."""
        rows = []
        if not tasks:
            return rows
        task_ids = tasks.ids
        task_pos = {tid: pos for pos, tid in enumerate(task_ids)}

        budget_lines = self.env["project.cashflow.budget.line"].search([
            ("task_id", "in", task_ids),
            ("type", "=", "expense"),
        ])
        for bl in budget_lines:
            category = bl.category or "other"
            amount_planned = abs(bl.amount)
            src = self._resolve_source_line(bl)
            accessors = self._source_accessors(src._name) if src else None
            if src and accessors:
                product = accessors["product"](src) or False
                qty_planned = accessors["qty_planned"](src) or 0.0
                qty_executed = accessors["qty_executed"](src) or 0.0
                uom_name = accessors["uom"](src) or ""
                price_unit = accessors["price_unit"](src) or 0.0
                name = accessors["name"](src) or bl.name
                norm_time_unit = (
                    accessors["norm"](src) if "norm" in accessors else 0.0
                )
                source_model = src._name
                source_res_id = src.id
            else:
                # Manual / unresolved budget line: keep it as a single-unit row
                # valued at the planned budget amount.
                product = False
                qty_planned = 1.0
                qty_executed = 0.0
                uom_name = ""
                price_unit = amount_planned
                name = bl.name
                norm_time_unit = 0.0
                source_model = False
                source_res_id = False
            rows.append({
                "category": category,
                "task_id": bl.task_id.id,
                "budget_line_id": bl.id,
                "source_model": source_model,
                "source_res_id": source_res_id,
                "name": name or "",
                "product_id": product and product.id or False,
                "uom_name": uom_name,
                "qty_planned": qty_planned,
                "qty_executed": qty_executed,
                "price_unit": price_unit,
                "amount_planned": amount_planned,
                # Minutes of labor per material unit (0 for non-material or
                # unnormed lines). The deviz/statement couples the manoperă
                # from this: hours = qty * norm_time_unit / 60.
                "norm_time_unit": norm_time_unit or 0.0,
            })
        rows.sort(key=lambda r: (
            task_pos.get(r["task_id"], 0),
            CATEGORY_ORDER.index(r["category"]) if r["category"] in CATEGORY_ORDER else len(CATEGORY_ORDER),
        ))
        return rows
