# Ghid developer — Închidere șantier

## Pentru dezvoltatori

## Model de referință

Închiderea urmează închiderea de perioadă din Odoo 19 Enterprise (`account_reports`,
`account.return` / `account.return.check`), reimplementată fără dependență de Enterprise și fără
JavaScript:

| `account.return` | `construction.site.closing` |
|------------------|-----------------------------|
| `state` (`new` → `reviewed` → …), `is_completed` | `state`: `new` → `reviewed` → `closed` |
| `check_ids`, `unresolved_check_count`, `resolved_check_count` | aceleași |
| `refresh_checks()` → `_run_checks()` → `_check_suite_*()` | aceleași nume |
| `action_validate()` + `_check_failing_checks_in_current_stage()` | `action_validate()` |
| `_proceed_with_locking()` | `action_close()` |
| `action_reset_*()` | `action_reset()` (din *Verificat*), `action_reopen()` (din *Închis*) |
| check: `code`, `name`, `message`, `result` (`todo`/`reviewed`/`anomaly`), `refresh_result`, `approver_ids`, `records_count`, `action`, `action_review()` | aceleași (fără `supervised`, `type='file'`, șabloane) |
| schimbarea manuală a rezultatului → notă în chatter, `refresh_result = False` | `action_mark_reviewed()`, `action_reset_result()` |

## Dependențe

| Modul | De ce |
|-------|-------|
| `construction_site` | depozitul șantierului (`warehouse_id`, `supply_warehouse_id`, `consume_loc_id`), consumul pe sarcini (`consumeProducts`, `need_consume`), returul (`runReverseMaterials`, `_prepareRemainingMaterialsTransfer`), decontul (`project.site.invoice`, `planned_revenue_company`/`revenue_company` pe sarcini), grupul `group_construction_manager`; aduce tranzitiv `sale_timesheet` (→ `sale_project`) și `purchase_stock` (→ `stock_account`) |

Corecții făcute în `construction_site` (19.0.0.4.7) pentru închidere, cu teste în
`tests/test_site_stock_flow.py` și migrare `migrations/19.0.0.4.7/post-migration.py` (recalculează
`received_qty` pe liniile cu consum):

- `runReverseMaterials`: `stock.reference` primește `name` (obligatoriu în Odoo 19);
- `_get_site_return_moves` și `_compute_moves`: mișcările spre / dinspre locația de consum nu mai
  sunt retururi / recepții, când locația e în afara depozitului;
- `_prepareRemainingMaterialsTransfer`: stocul se cere o singură dată pe produs și locație (din
  `stock.quant`, fără stocul altui proprietar), nu pe fiecare linie de sarcină și pe fiecare
  sublocație;
- `consumeProducts`: liniile cu rest ≤ 0 nu mai creează mișcări inverse.

## Arhitectură

```
construction_site_closing/
├── models/
│   ├── construction_site_closing.py        # documentul, verificările, acțiunile, stările
│   ├── construction_site_closing_check.py  # o verificare
│   ├── project_project.py                  # butonul, căutările pe șantier, `site_sales_locked`
│   ├── sale_order.py                       # vânzări blocate pe șantier
│   ├── account_move_line.py                # fără refacturare pe șantier blocat
│   └── account_analytic_line.py            # refacturarea retrasă cât șantierul e deschis
├── migrations/19.0.1.3.1/post-migration.py # legătura cost → linia de refacturare, din liniile analitice
├── views/
│   ├── construction_site_closing_views.xml # form (statusbar + listă verificări), list, search, meniu
│   └── project_project_views.xml           # buton în proiect; „Return of materials” ascuns pe proiect arhivat
├── security/                               # ACL group_construction_manager; regulă multi-companie
├── i18n/ro.po
└── tests/
    ├── test_site_closing.py
    └── test_sale_lock.py
```

## Modele

### `construction.site.closing` (`mail.thread`, `mail.activity.mixin`)

| Câmp | Note |
|------|------|
| `project_id` | obligatoriu, unic (`_project_uniq`), `ondelete='cascade'` |
| `company_id` | stocat: compania proiectului sau compania curentă |
| `state` | `new`, `reviewed`, `closed`; tracking |
| `check_ids` | `construction.site.closing.check` |
| `archive_analytic`, `analytic_archived` | opțiunea și faptul că închiderea a arhivat contul (pentru redeschidere) |
| `reviewed_date`/`reviewed_by_id`, `closed_date`/`closed_by_id` | cine și când |
| `warranty_months` | Integer, implicit `24`, tracking; în formular vizibil doar la `closing_type = 'warranty'`, `readonly` când `site_archived` |
| `warranty_end_date` | Date calculat, stocat, tracking: `closed_date + warranty_months` (`fields.Date.add`) doar pentru `closing_type = 'warranty'` și `closed_date` setat, altfel gol; `@api.depends('closing_type', 'closed_date', 'warranty_months')`. În formular după închidere, în listă coloană opțională |
| `name` | Calculat, stocat: „Închidere <proiect>”; `@api.depends('project_id.name')`, deci urmează un proiect redenumit (de ex. cu un cod nou). Migrarea 19.0.1.3.2 recalculează `name` și `warranty_end_date` pentru închiderile existente (dependențele erau încurcate: sfârșitul garanției nu se calcula la închidere) |

### `construction.site.closing.check`

`closing_id`, `code` (unic pe închidere), `sequence`, `section` (`stock`/`accounting`/`invoicing`),
`name`, `message`, `result`, `refresh_result`, `approver_ids` (`active_test=False`, ca utilizatorii
inactivi să rămână vizibili), `records_count`, `action` (Json, dicționarul acțiunii).

### `project.project` (extensie)

| Metodă | Ce întoarce |
|--------|-------------|
| `action_open_site_closing()` | documentul de închidere (creat la prima apăsare), reîmprospătat |
| `_get_site_locations()` | locațiile `child_of` vederea depozitului, inclusiv arhivate |
| `_get_site_stock_locations()` | cele `internal`/`transit`, fără `consume_loc_id` |
| `_get_site_open_moves()` | mișcări nefinalizate cu sursa sau destinația în locațiile depozitului (locația de consum comună nu contează) |
| `_get_site_consume_moves()` | mișcări `done` stoc șantier → consum și înapoi |
| `_get_site_sale_orders()` | `_get_sale_orders()` ∪ `sale_order_id` ∪ comenzi cu linii pe contul analitic; doar `sale` |
| `_get_site_purchase_lines()` | linii `purchase` cu `project_id`, din materialele sarcinilor sau pe contul analitic |
| `_get_site_draft_moves(move_types, lines)` | documente ciornă pe contul analitic (domeniu ORM, acceptă chei multi-plan) sau create din `lines` |
| `site_sales_locked` (stocat, indexat) | șantier arhivat, în etapa *Garanție* sau cu închiderea `closed`; dependențe `active`, `stage_id`, `site_closing_ids.state` |
| `_get_sales_locked_sites_of_accounts(account_ids)` | șantierele blocate ale conturilor, fără conturile folosite și de un proiect activ deblocat |

### `sale.order` / `sale.order.line` (extensie)

- `project_id`: domeniul `sale_project` plus `('site_sales_locked', '=', False)`;
- `_get_sales_locked_sites()`: `_get_sales_locked_sites_for()` pe liniile comenzii, fără
  secțiuni, note, avansuri și linii de refacturare (`is_expense`);
- `_get_sales_locked_sites_for(products, distributions)`: proiectul comenzii, proiectul
  produselor (sarcini în proiect existent) și conturile analitice ale distribuțiilor date;
- `_get_reinvoice_locked_sites(product, distribution)`: regula pentru o linie de refacturare,
  folosită de filtrul refacturării, de constrângerea liniei și de `action_confirm()`. E
  `_get_sales_locked_sites_for()` pe linie; când comanda nu are *Proiect* și costul nu e pe
  contul unui proiect deschis al liniilor ei (un cont comun oarecare, de exemplu de
  departament, nu contează), se adaugă șantierele blocate ale liniilor (comanda e atunci a
  acelor șantiere);
- `_check_site_sales_lock()` (`ValidationError`, prin `_raise_site_sales_lock(sites)`): la
  `@api.constrains('project_id')`, la constrângerea liniei (`analytic_distribution`,
  `product_id`) și înaintea `action_confirm()`;
- constrângerea liniei de refacturare (`is_expense`) verifică doar linia, cu
  `_get_reinvoice_locked_sites()`. E exact regula din `_sale_create_reinvoice_sale_line`, deci
  postarea unei facturi de furnizor nu ajunge niciodată la eroare, iar o refacturare veche pe
  alt șantier nu blochează comanda;
- `action_confirm()` verifică în plus, cu aceeași regulă, liniile de refacturare fără linii
  analitice (fără cost în spate, de exemplu copiate cu comanda): ele sunt vânzări noi.

### `account.move.line` (extensie)

- `_sale_create_reinvoice_sale_line()`: ia maparea standard (`_sale_determine_order()`:
  `sale_project`, `sale_expense`) și scoate liniile pentru care
  `order._get_reinvoice_locked_sites(produs, distribuția liniei)` găsește un șantier blocat;
  restul trece prin `super()`. Filtrul nu stă în `_sale_determine_order()`, pentru că
  `project_sale_expense` nu cheamă `super()` acolo și, instalat după acest modul, l-ar ocoli.
- `site_reinvoice_line_id` / `site_reinvoice_qty` (`copy=False`): linia de vânzare pe care
  `super()` a refacturat costul și cantitatea de atunci, în unitatea liniei de vânzare
  (`_site_reinvoice_qty()`). Se scriu pentru fiecare linie refacturată; rămân la *Resetează în
  ciornă* și la modificarea analiticului (Odoo șterge doar liniile analitice).
- `_can_keep_site_reinvoice(order)`: linia scoasă se leagă la loc de **propria** linie de
  refacturare dacă aceasta e pe aceeași comandă, cu același produs, și cantitatea (convertită în
  unitatea liniei de vânzare) nu a crescut. Altfel cantitatea livrată a vânzării ar scădea la
  zero (o vânzare deja facturată ar cere o notă de credit). Legătura e exactă: o factură nouă
  nu poate lua linia altei facturi, iar două linii identice nu pot lua aceeași linie de vânzare.
- `_keep_site_reinvoice()`: pentru o cheltuială de angajat (`sale_expense` instalat), dacă
  linia de vânzare nu mai are cheltuiala (`sale_expense` o golește la resetarea în ciornă), o
  leagă la loc și, pe o comandă neblocată (`locked`), repune cantitatea comandată. Pe o comandă
  blocată cantitatea e un câmp protejat: rămâne cum a lăsat-o `sale_expense`.
- altfel, refacturarea nu se face și pe factură se postează o notă pentru linie. Odoo creează
  liniile analitice linie cu linie, deci nota e una pe linie.
- migrarea 19.0.1.3.1 completează legătura din `account_analytic_line.so_line` pentru
  costurile refacturate înainte de actualizare, când unitatea liniei de factură e cea a liniei
  de vânzare (altfel lasă linia fără legătură: nota, ca înainte).

### `account.analytic.line` (extensie)

- `unlink()`: când se șterg liniile analitice ale unui cost refacturat (ciornă, anulare,
  analitic schimbat) cât șantierul **nu** e blocat, legătura `site_reinvoice_line_id` se
  șterge: refacturarea retrasă nu revine după închidere. Pe un șantier blocat legătura rămâne.

## Algoritmi

### `refresh_checks()`

Doar pentru închiderile `new`: `_run_checks()` întoarce lista de valori; verificarea existentă cu
același `code` se actualizează (fără `result` dacă `refresh_result` e fals), cele noi se creează,
cele dispărute se șterg. Se apelează din `action_open_site_closing`, după fiecare acțiune pe stoc,
din *Reîmprospătează*, *Validează*, *Resetează*, *Redeschide* și `action_reset_result`.

### Verificări (`_check_suite_stock`, `_check_suite_accounting`, `_check_suite_invoicing`, `_check_suite_settlement`)

| Cod | `anomaly` dacă | Note |
|-----|-----------------|------|
| `stock_remaining` | quant-uri `quantity != 0` în `_get_site_stock_locations()` | acțiune listă `stock.quant` |
| `stock_open_moves` | `_get_open_operations()` | transferurile mișcărilor `_get_site_open_moves()` (mișcările, dacă există mișcări fără transfer) |
| `stock_to_consume` | sarcini cu `need_consume` | `need_consume` nu are `depends`: cache invalidat înainte |
| `accounting_stock_value` | `Σ quant.value ≠ 0` (sudo: câmpul cere `stock.group_stock_manager`) | |
| `accounting_consumption` | consumuri cu `_should_create_account_move()`, cu valoare, fără `account_move_id` postat (mutările fără valoare — cost zero, marfă ținută pentru un owner — nu au notă) | `todo` dacă există consumuri și niciunul în evaluare perpetuă; valoarea consumată = `Σ value` spre consum − `Σ value` înapoi |
| `sale_to_invoice` | linii cu `untaxed_amount_to_invoice ≠ 0` (pe linie, ca semnele să nu se compenseze) | sume convertite în moneda companiei la data zilei; verificările de facturare citesc cu `sudo()`: administratorul de șantier nu are drepturi de vânzări sau achiziții |
| `sale_settlement` | sarcini rădăcină cu `planned_revenue_company > revenue_company` | doar dacă există `project.site.invoice` pe proiect sau pe o sarcină a lui |
| `sale_draft_invoices` | `_get_site_draft_moves(get_sale_types(), linii vânzare)` | |
| `purchase_to_receive` | linii `consu` sau cu `purchase_method == 'receive'` și `qty_received < product_qty` | |
| `purchase_to_bill` | `qty_to_invoice ≠ 0` | |
| `purchase_draft_bills` | `_get_site_draft_moves(get_purchase_types(), linii achiziție)` | |

### Stări și acțiuni

| Metodă | Comportament |
|--------|--------------|
| `action_consume_remaining` | `new`; fără operațiuni în curs (altfel `RedirectWarning` cu `_get_open_operations()`); `need_consume` → `consumeProducts(force=True)`; reîmprospătare |
| `action_return_remaining` | `new`; fără operațiuni în curs; `runReverseMaterials()`; reîmprospătare |
| `action_archive_warehouse` / `_archive_warehouse` | stoc și operațiuni reale zero; `warehouse.sudo().action_archive()` (cere *Inventar: Administrator*, pe care administratorul de șantier nu îl are; Odoo: tipuri de operațiuni, locații, rute proprii, reguli) + rutele `supplied_wh_id = depozit`; notă pe proiect |
| `action_validate` | `new`; reîmprospătare; refuz dacă există `todo`/`anomaly`; `reviewed` + dată/utilizator |
| `action_reset` | `reviewed` → `new`; reîmprospătare |
| `action_close` | `reviewed`; `_close_site()`; rezumat (cu tipul) pe proiect și pe închidere; `closed` |
| `action_reopen` | `closed` → `new`; `_reopen_site()`; reîmprospătare |
| `_close_site` | după `closing_type`: `warranty` → `_set_project_stage(project_stage_warranty)` (sudo; reține `previous_stage_id`); altfel `_archive_site()`. **Punct de extensie** pentru tipuri noi (`selection_add` pe `closing_type`) |
| `_archive_site` | `_archive_warehouse`; `project.sudo().action_archive()` (Odoo arhivează și sarcinile; administratorul de șantier nu are mereu drept de administrator de proiect); cont analitic (sudo) dacă `archive_analytic` și niciun alt proiect activ nu îl folosește; `site_archived`, `analytic_archived` |
| `action_close_definitively` | `closed` și `not site_archived` (altfel `UserError`); `_archive_site()`; notă pe închidere și proiect |
| `_reopen_site` | dacă `site_archived`: dezarhivează (sudo) proiectul (cu sarcinile), contul analitic dacă `analytic_archived`, depozitul și rutele lui de reaprovizionare; refacere `previous_stage_id`. **Punct de extensie** pereche cu `_close_site` |

Notele pe proiect se postează cu `sudo()` (`_post_on_project`); autorul rămâne utilizatorul curent.

Câmpuri noi: `closing_type` (`warranty` / `definitive`, implicit `definitive`), `site_archived`,
`previous_stage_id`, `warranty_months`, `warranty_end_date` (citite de `construction_site_dashboard_closing`
și `construction_site_fsm`). Date: etapa de proiect `project_stage_warranty` („Warranty” / „Garanție”,
noupdate). Migrarea 19.0.1.1.0 marchează `site_archived` pe închiderile deja închise (toate erau
definitive).

## Puncte de extensie

| Punct | Exemplu |
|-------|---------|
| `_run_checks()` (`super()` + listă proprie) | verificări noi (de exemplu, devize, subcontractare, garanții) |
| `_check_suite_*()` | modificarea unei secțiuni (de exemplu, soldul contului de stoc al gestiunii în localizarea RO) |
| `_check_vals()` | forma standard a unei verificări pe un set de înregistrări |
| `project.project._get_site_*()` | alte legături între documente și șantier |
| `_close_site()` / `_reopen_site()` (cu `selection_add` pe `closing_type`) | tipuri noi de închidere (de exemplu, cu O&M) și arhivarea documentelor altor module; `l10n_ro_construction_site_closing` recepționează aici lucrările în curs (332 / 331), la orice tip |
