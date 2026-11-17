# Ghid developer — Import subcontractări din fișierul de plan

## 1. Ce conține modulul

Un singur fișier: `models/construction_import_mixin.py`. Extinde
`construction.site.import.mixin` din `construction_site_product_import` și
adaugă o intrare în registrul de blocuri.

Extinderea se face pe **mixin**, nu pe `project.task`: doar așa blocul este
văzut de toate cele trei puncte de intrare ale importului — `project.project`,
`project.task` și wizard-ul `project.task.product.import`.

## 2. Specul blocului

```python
sections["subcontracting"] = {
    "label": _("Subcontracting"),
    "field": "task_subcontracting_ids",
    "item_field": "product_id",
    "resolver": "_import_resolve_subcontracting",
    "qty_field": "planned_qty",
    "cost_field": "planned_cost_unit",
    "total_cost_field": "planned_cost",
    "flag_field": "subcontracting_ok",
}
```

- `cost_field` este costul unitar, scris verbatim. Atenție:
  `project.task.subcontracting.planned_cost_unit` este `fields.Integer`, deci
  valorile cu zecimale se trunchiază — proiectarea modulului de subcontractări,
  nu a importului.
- `total_cost_field` se scrie ca `-cost × qty`, dar **numai** dacă proiectul are
  `task_edit_price`. Acolo `_compute_planned_cost` nu atribuie nimic, tocmai ca
  să nu șteargă o valoare introdusă manual (vezi comentariul de pe câmp), deci
  totalul trebuie scris explicit. Fără bifă, calculul îl derivă din costul unitar
  și scrierea ar fi inutilă.
- `flag_field` este bifa care face blocul vizibil pe formularul sarcinii;
  `_import_reveal` o pune pentru sarcinile care au primit linii.

Cuvintele care deschid blocul (`subcontractari`, `subcontractare`,
`subcontractanti`, `subantreprenori`, `subcontracting`) sunt în
`KNOWN_SECTIONS`, în `outline_reader` — tabelul de parsare este comun, iar
`_import_section_aliases` îl filtrează la blocurile care au handler.

## 3. Rezolvarea denumirii

`_import_resolve_subcontracting` refolosește `_import_find_product` din mixin-ul
de bază (referință internă, nume exact, dicționar `construction.product.mapper`,
nume case-insensitive) și, dacă nu găsește nimic, creează un produs::

    {"name": ..., "type": "service", "purchase_ok": True,
     "service_tracking": "no"}

Serviciu, nu consumabil: subcontractarea se cumpără, nu se consumă din stoc.
`_import_creates_products()` întoarce `False` pe wizard, deci acolo o denumire
necunoscută este o eroare, nu un produs nou.

## 4. Extindere

Pentru a schimba cum arată produsul creat, suprascrie
`_import_resolve_subcontracting` pe mixin. Pentru a scrie câmpuri suplimentare pe
linie, suprascrie `_import_line_vals` și tratează `spec["field"] ==
"task_subcontracting_ids"`.
