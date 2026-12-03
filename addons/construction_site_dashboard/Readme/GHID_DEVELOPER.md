# Ghid developer — Dashboard-uri șantiere

## Arhitectură

| Componentă | Fișier | Rol |
|------------|--------|-----|
| `construction.site.state.mixin` | `models/construction_site_state_mixin.py` | Mixin abstract moștenit de toate rapoartele SQL: câmpul `site_state` și expresiile SQL ale stării. |
| `construction.site.portfolio.report` | `models/construction_site_portfolio_report.py` | Raport SQL (`_auto = False`, `_table_query`), un rând pe proiect (inclusiv arhivate). |
| `project.project` (extensie) | `models/project_project.py` | `site_state` calculat și căutabil, prin portofoliu. |
| `construction.site.product.profitability.report` | `models/construction_site_product_profitability_report.py` | Raport SQL, un rând pe task principal (produsul liniei de contract): marja pe linie de contract. |
| `construction.site.cash.report` | `models/construction_site_cash_report.py` | Raport SQL pe zile: buget planificat (venit/cost), facturat, încasat (la data reconcilierii, fără TVA), cost realizat din linii analitice. |
| `construction.site.material.report` | `models/construction_site_material_report.py` | Raport SQL, un rând pe material planificat (`project.task.product`): cantități, valori la cost unitar planificat, stare, întârziere. |
| Dashboard-uri | `data/files/*.json`, `data/dashboards.xml` (+ modulele `construction_site_dashboard_*`) | Fișiere o-spreadsheet generate de `tools/gen_dashboards.py`; un singur grup în bara laterală (`spreadsheet_dashboard_group_construction`), ordinea din `sequence`. |
| Extensie devize | `construction_site_dashboard_work_statement/models/construction_site_portfolio_report.py` | Suprascrie `_progress_join()` în ambele rapoarte. |
| Extensie închidere | `construction_site_dashboard_closing` | Suprascrie `_site_closing_join()` / `_site_state_sql()`; dashboard *Șantiere în garanție*. |
| Extensie garanții | `construction_site_dashboard_guarantee` | Suprascrie `_guarantee_join()`. |
| Extensie Field Service | `construction_site_dashboard_fsm` | Raport și dashboard *Intervenții după recepție* (task-urile Field Service ale șantierului, create după recepție). |

## Starea șantierului (`construction.site.state.mixin`)

`site_state` = `execution` / `warranty` / `closed` (`SITE_STATE_SELECTION`), `readonly`. Rapoartele
(portofoliu, cash, materiale, profitabilitate pe produs și cele din modulele `construction_site_dashboard_*`)
îl calculează în SQL cu:

| Metodă | Implicit | Rol |
|--------|----------|-----|
| `_site_closing_join(project="p")` | `LEFT JOIN` gol, alias `closing` (`project_id`, `closed_date`, `warranty_end_date`) | Datele închiderii; suprascris de `construction_site_dashboard_closing`. |
| `_site_state_sql(project="p")` | `CASE WHEN p.active THEN 'execution' ELSE 'closed' END` | Expresia stării; poate folosi aliasul `closing`. |
| `_table_sql` (proprietate) | `self.env.flush_all()` + `super()` | Rapoartele citesc tabele din afara `_depends` (închideri, plăți, garanții, pontaje): totul se scrie în DB înainte de interogare. |

Rapoartele **nu mai filtrează** `p.active`: șantierele arhivate rămân, cu starea `closed`.

`project.project.site_state`: `compute` citește portofoliul (`sudo`, `active_test=False`);
`search` (`=`, `!=`, `in`, `not in`) caută în portofoliu și întoarce `[('id', 'in'/'not in', ids)]`.
Folosit de filtrul global pe modelele legate de proiect (lanț `project_id.site_state`).

## Interogarea portofoliului (3 niveluri)

1. `_base_query()` — sume pe proiect, în moneda companiei:
   - `main`: task-urile cu `parent_id IS NULL` → venit planificat, cost planificat, cost realizat
     (costurile negative din model devin pozitive);
   - `cat`: toate task-urile → costuri pe categorii (`_category_columns()`; coloană lipsă → `0.0`);
   - `inv`: linii de factură client postate, pe conturi de venit, legate prin `task_id` →
     facturat = `-balance`, încasat = facturat × (1 − rest de plată / total);
   - `progress`: `_progress_join()` → contractat, executat (implicit 0);
   - `closing`: `_site_closing_join()` → `closing_date`, `warranty_end_date`;
   - `after_reception` (`LATERAL`): `SUM(-amount)` al liniilor analitice negative pe `p.account_id`
     cu `date > closing.closed_date`;
     `warranty_cost` = `after_reception + warranty_interventions`;
   - `guarantee`: `_guarantee_join()` (implicit gol) → `guarantee_balance`, `guarantee_expiration`.
2. `_progress_query()` — valoare contract, progres (plafonat la 1), valoare realizată.
3. `_table_query` — buget pentru progres, depășire, cost estimat la final, marje, nivel și motiv de risc;
   `warranty_days_left = warranty_end_date - CURRENT_DATE`, `warranty_expiring = site_state = 'warranty'
   AND warranty_days_left <= 90`; `risk_level` / `risk_reason` sunt `NULL` când `site_state <> 'execution'`.

Câmpuri noi pe portofoliu: `site_state`, `closing_date`, `warranty_end_date`, `warranty_cost`
(„Cost după recepție”), `warranty_days_left` (`aggregator=None`), `warranty_expiring`,
`guarantee_balance` („Rețineri de recuperat”), `guarantee_expiration`.

**Încasat** = facturat × (1 − `amount_residual_signed` / `amount_total_signed`): doar plățile
reconciliate pe factură. În Odoo 19 o plată fără notă contabilă lasă factura `in_payment`, cu
rest de plată neschimbat până la reconcilierea bancară, deci nu e numărată.

Compania și moneda vin din task-uri când proiectul nu are companie (Odoo 19 permite).

## Algoritmi

```
valoare_contract = contractat dacă > 0, altfel venit_planificat
progres          = min(executat / contractat, 1) sau min(facturat / venit_planificat, 1)
valoare_realizată= executat (cu devize) sau facturat
buget_progres    = cost_planificat × progres
depășire         = max(cost − buget_progres, 0)
cost_final_est   = max(cost / progres, cost)  (fără progres: max(cost_planificat, cost))
marjă_estimată   = valoare_contract − cost_final_est
```

Risc: `_risk_conditions()`; atenție: `_warning_conditions()`. Ambele întorc `{motiv: condiție SQL}`;
`risk_reason` le concatenează.

## Puncte de extensie

| Metodă / atribut | Pentru |
|------------------|--------|
| `_progress_join()` | altă sursă pentru contractat / executat |
| `_site_closing_join()`, `_site_state_sql()` (pe mixin) | regula stării șantierului, în toate rapoartele deodată |
| `_guarantee_join()` | rețineri de garanție (alias `guarantee`: `project_id`, `balance`, `expiration`) |
| `_risk_conditions()`, `_warning_conditions()` | reguli de risc noi (adăugați chei în dicționar) |
| `_risk_cost_ratio`, `_warning_margin_gap`, `_warning_wip_ratio`, `_warning_unpaid_ratio` | praguri |
| `_cost_categories` | categorii de cost noi (coloana `<categorie>_cost_company` pe `project.task`) |
| `_depends` | adăugați câmpurile citite de SQL nou, ca ORM-ul să facă flush înainte de interogare |

## Dashboard-uri JSON

Generatorul `tools/gen_dashboards.py` scrie toate fișierele (inclusiv `closed_sites_dashboard.json` și pe cele din modulele
`construction_site_dashboard_employee/_equipment/_transport/_planning/_work_statement/_closing/_fsm`).
Reguli de layout (stil Odoo):

- foaia vizibilă are exact `WIDTH = 1100` px pe coloane (`colNumber` = numărul de coloane) — altfel
  conținutul nu e centrat;
- cel mult 3 carduri pe rând (`Sheet.cards`), un grafic lat sau două pe rând (`Sheet.charts`),
  secțiuni cu titlu și bordură jos (`Sheet.section`);
- valorile pentru carduri/grafice stau pe foaia ascunsă `Date`;
- pivoturile dinamice au limită de rânduri (`=PIVOT(id;n)`) și spațiu rezervat, ca să nu dea `#SPILL`;
- gruparea pe dată în pivot: `{"fieldName": "date", "granularity": "month"}`; în formule
  `PIVOT.VALUE(id;"măsură";"date:month";DATE(an;lună;1))`;
- cardurile cu text sub valoare au `humanize: false` (altfel textul nu se afișează);
- identificatorii sunt deterministici: regenerarea produce același JSON;
- filtrul global *Stare șantier* se adaugă cu `add_state(ids, filters, [(fieldMatching, lanț)], implicit)`:
  lanț `site_state` pe rapoartele cu mixin, `project_id.site_state` pe modelele legate de proiect;
  fără `implicit` → toate stările;
- toate dashboard-urile (și cele din modulele-punte) folosesc grupul unic
  `construction_site_dashboard.spreadsheet_dashboard_group_construction`; ordinea în meniu e dată
  de `sequence` (10 Portofoliu … 150 Șantiere închise). Migrarea `19.0.0.5.0` mută dashboard-urile
  din grupurile vechi înainte ca acestea să fie șterse;
- dashboard-ul *Profitabilitate pe produse și categorii* citește `project.task.cost.product.report`
  (din `construction_site`): pivotul 4 pe `product_parent_categ_id` (tabelul și graficul), pivotul 1
  categorie părinte → categorie → produs, pivotul 2 șantier → categorie părinte, pivotul 3 totalurile.
  Venitul: `planned_revenue_company` / `revenue_company` ale task-ului principal (arbore recursiv
  `tree`), împărțite după `planned_cost / SUM(planned_cost) OVER (PARTITION BY root)`; rândul
  `cost_type = 'none'` păstrează venitul task-urilor principale fără cost planificat; *Stare șantier* prin `project_id.site_state`. Fiecare modul de resurse își adaugă
  liniile în raport prin `_cost_parts()`; manopera ia produsul din `_employee_product_sql()`.

- Versiune o-spreadsheet `18.5.10`; formulele se scriu cu separator `,`.
- Odoo 19 afișează doar **prima foaie** a unui dashboard; foile de date sunt ascunse (`isVisible: false`).
- Legăturile spre meniuri (`odoo://ir_menu_xml_id/...`) trebuie să indice meniuri cu acțiune,
  vizibile utilizatorilor dashboard-ului; Odoo validează fișierul la instalarea în modul test.
- Culori per serie doar în graficele `bar` (`dataSets[].backgroundColor`); pie-urile nu permit
  culori per felie.
- P&L: `ODOO.BALANCE(ODOO.ACCOUNT.GROUP("<tip cont>"), "<lună>/<an>")`, independent de planul de conturi.
- Modificați scriptul și regenerați (`python3 construction_site_dashboard/tools/gen_dashboards.py .`
  din rădăcina repo-ului); nu editați JSON-ul de mână.
