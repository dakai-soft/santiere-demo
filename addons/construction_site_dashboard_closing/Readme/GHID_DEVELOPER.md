# Ghid developer — Dashboard șantiere în garanție

## Arhitectură

Modul-punte: `depends = construction_site_dashboard, construction_site_closing`,
`auto_install = True`. Fără modele noi, fără câmpuri noi.

| Componentă | Fișier | Rol |
|------------|--------|-----|
| `construction.site.state.mixin` (extensie) | `models/construction_site_state_mixin.py` | Suprascrie `_site_closing_join()` și `_site_state_sql()`. |
| Dashboard *Șantiere în garanție* | `data/dashboards.xml`, `data/files/warranty_dashboard.json` | Grupul `construction_site_dashboard.spreadsheet_dashboard_group_construction_aftercare`, acces `construction_site.group_construction_team_leader`, `sequence` 10. |

Mixin-ul este moștenit de toate rapoartele SQL ale dashboard-urilor (portofoliu, cash, materiale,
profitabilitate pe produs, intervenții etc.), deci suprascrierea schimbă starea peste tot.

## Metode

### `_site_closing_join(project="p")`

`LEFT JOIN` cu aliasul `closing`: ultima închidere în starea `closed` a proiectului
(`DISTINCT ON (project_id) ... ORDER BY project_id, id DESC`), cu coloanele `project_id`,
`closed_date`, `warranty_end_date`, `closing_type`, `site_archived`.

### `_site_state_sql(project="p")`

```sql
CASE WHEN NOT p.active OR closing.site_archived THEN 'closed'
     WHEN closing.closing_type = 'warranty' OR p.stage_id = <project_stage_warranty> THEN 'warranty'
     ELSE 'execution' END
```

Etapa vine din `construction_site_closing.project_stage_warranty` (`raise_if_not_found=False`;
dacă lipsește, condiția pe etapă se omite).

## Câmpuri folosite din portofoliu

Definite în `construction_site_dashboard` (`construction.site.portfolio.report`); acest modul le
umple prin `closing`:

| Câmp | Calcul |
|------|--------|
| `closing_date` | `closing.closed_date` |
| `warranty_end_date` | `closing.warranty_end_date` |
| `warranty_cost` | `SUM(-amount)` al liniilor analitice negative pe `p.account_id` cu `date > closed_date` (include pontajele intervențiilor Field Service, care sunt pe contul șantierului) |
| `warranty_days_left` | `warranty_end_date - CURRENT_DATE` |
| `warranty_expiring` | `site_state = 'warranty' AND warranty_days_left <= 90` |
| `risk_level`, `risk_reason` | `NULL` când `site_state <> 'execution'` |

## Dashboard

Generat de `construction_site_dashboard/tools/gen_dashboards.py` (nu editați JSON-ul de mână).
Toate pivoturile, lista și graficele au domeniul `[("site_state", "=", "warranty")]`; lista e
ordonată după `warranty_end_date` crescător; culorile (roșu < 30, chihlimbar ≤ 90 zile) sunt
formatări condiționale pe coloana *Zile rămase*. Filtre globale: Șantier, Manager proiect, Client.

## Puncte de extensie

| Punct | Pentru |
|-------|--------|
| `_site_state_sql()` | stări noi (de exemplu *În O&M*) — adăugați valoarea și în `SITE_STATE_SELECTION` |
| `_site_closing_join()` | alte coloane din închidere; păstrați aliasul `closing` și coloanele existente |
| `_depends` pe rapoarte | nu e necesar pentru `construction_site_closing`: `_table_sql` face `flush_all()` |
