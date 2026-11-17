# Ghid developer — Import transport din fișierul de plan

## 1. Ce conține modulul

Un singur fișier: `models/construction_import_mixin.py`. Extinde
`construction.site.import.mixin` din `construction_site_product_import` și
adaugă o intrare în registrul de blocuri.

Extinderea se face pe **mixin**, nu pe `project.task`: doar așa blocul este
văzut de toate cele trei puncte de intrare ale importului — `project.project`,
`project.task` și wizard-ul `project.task.product.import`.

## 2. Specul blocului

```python
sections["transport"] = {
    "label": _("Transport"),
    "field": "task_transport_ids",
    "item_field": "transport_id",
    "resolver": "_import_resolve_transport",
    "qty_field": "planned_kms",
    "cost_field": "km_cost",
    "flag_field": "transport_ok",
}
```

Coloana de cantitate a fișierului scrie `planned_kms`: pentru transport unitatea
este kilometrul, nu ora. `cost_field` este costul unui kilometru și se scrie
verbatim — `km_cost` este un câmp calculat și stocat din datele vehiculului, iar
scrierea lui urmează precedentul deja folosit de modulele de plan pentru
manoperă și utilaje.

Nu există `total_cost_field`: `planned_cost` se calculează din `planned_kms ×
km_cost`, deci scrierea costului unitar este suficientă.

Cuvintele care deschid blocul (`transport`, `transporturi`, `transports`) sunt în
`KNOWN_SECTIONS`, în `outline_reader` — tabelul de parsare este comun, iar
`_import_section_aliases` îl filtrează la blocurile care au handler.

## 3. Rezolvarea vehiculului

`_import_resolve_transport` caută în `fleet.vehicle`, în ordine:

1. `license_plate = nume` sau `name = nume` (exact);
2. `name =ilike nume` (fără diferență de literă mare/mică).

Fără potrivire → `ValidationError` cu numărul rândului. Vehiculele **nu** sunt
create: `project.task.transport.transport_id` este obligatoriu și un vehicul
inventat ar planifica un cost pe kilometru de zero, ceea ce ar strica bugetul în
liniște.

## 4. Extindere

Pentru a schimba ordinea de căutare (de exemplu a căuta după codul intern al
flotei), suprascrie `_import_resolve_transport` pe mixin. Pentru câmpuri
suplimentare pe linie, suprascrie `_import_line_vals` și tratează
`spec["field"] == "task_transport_ids"`.
