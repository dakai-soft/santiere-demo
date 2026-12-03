# Ghid testare — Dashboard-uri șantiere

## Scenarii manuale

| # | Scenariu | Pași | Rezultat așteptat |
|---|----------|------|-------------------|
| 1 | Dashboard-urile apar | Utilizator *Administrator* → Dashboards. | O singură secțiune, *Construction Site*, cu câte un meniu pe dashboard, în ordinea: Portofoliu, Fișă șantier, Profitabilitate pe produse și categorii, … Șantiere închise. |
| 2 | Acces șef de echipă | Utilizator *Executor* → Dashboards. | Vede Portofoliul; nu vede Profitabilitate pe produse și P&L. |
| 3 | Fără dublări | Task principal cu sub-task, costuri pe ambele. | Costul șantierului = costul task-ului principal (care include sub-task-ul). |
| 4 | Risc: cost peste progres | Venit planificat 2.000, cost planificat 1.000, factură 1.000, cost realizat 600. | Progres 50%, buget pentru progres 500, depășire 100, nivel *Risc*, motiv „cost peste buget”. |
| 5 | Atenție: încasări | Factură 1.000, plată 400. | Încasat 400, neîncasat 600, nivel *Atenție*, motiv „încasări întârziate”. |
| 6 | Progres din devize | Cu modulul de devize: deviz confirmat 10.000, situație 6.000. | Progres 60%, valoare realizată 6.000. |
| 7 | Costuri pe produse | Task cu material *Beton C25* (categoria *Structură / Beton*), 10 buc. planificate, cost realizat 1.200, 12 buc. recepționate. | În *Profitability by Product*: rând *Materials* cu produsul, categoria *Beton*, categoria părinte *Structură*, cantități 10 / 12, realizat 1.200, diferență = 1.200 − planificat. Test: `construction_site/tests/test_profitability_report.py::TestCostProductReport`. |
| 7c | Venitul împărțit pe produse | Task principal cu contract 1.000 și facturat 600; beton planificat 300 (realizat 400) pe task, oțel planificat 100 (realizat 50) pe sub-task; alt task principal cu contract 200 și fără costuri. | Beton: contract 750, facturat 450, marjă realizată 50; oțel: contract 250, marjă planificată 150; rând *Without Cost Lines* cu 200; total contract 1.200, facturat 600. Test: `test_revenue_split_by_planned_cost`. |
| 7b | Tipuri de cost | Șantier cu manoperă, utilaje, transport, subcontractare. | Câte un rând pe linie, pe tipul ei; utilajele și transportul *Fără produs*. Test: `test_every_cost_type_is_in_the_report`. |
| 7b | Raport Project Report pe categorii | *Construction Site → Reports → Project Report*, Group By *Product Category* > *Product*. | Task-ul și sub-task-urile lui apar sub categoria și produsul liniei de contract. |
| 8 | Filtre | Filtrați Portofoliul după Manager. | Cardurile, graficele și tabelul arată doar șantierele managerului. |
| 9 | P&L an anterior | Filtrul *Perioadă* pe anul trecut. | Trimestrele și graficul lunar arată anul ales; *An anterior* arată anul dinainte. |
| 10 | Drill-down | Click pe graficul *Marjă estimată pe șantier*. | Se deschide raportul *Portofoliu șantiere*. |
| 12 | Cash: planificat, facturat, încasat | Linie de buget cost 700, factură 1.000, plată 250. | Cost planificat 700, facturat 1.000, încasat 250 în *Cash flow șantiere*. |
| 13 | Stare materiale | Material 10 buc. la 100; comandă 0 / 5 / 10, recepție 0 / 4 / 10. | Necomandat → Comandat parțial (de recepționat 500) → De recepționat (600) → Recepționat; întârziat dacă data a trecut. |
| 14 | Layout | Deschideți fiecare dashboard pe un ecran lat. | Conținut centrat, cel mult 3 carduri pe rând, fără elemente tăiate. |
| 11 | Instalare minimă | Doar `construction_site` + acest modul. | Dashboard-urile se deschid; costurile pe categorii lipsă sunt 0. |
| 15 | Șantier arhivat | Șantier cu cost peste buget (risc); arhivați proiectul. | Rămâne în Portofoliu cu *Stare șantier* = *Închis*, fără nivel de risc; căutarea proiectelor după *Stare șantier* = *Închis* îl găsește. |
| 16 | Filtre implicite | Deschideți fiecare dashboard. | *Stare șantier* implicit conform tabelului din Ghidul utilizator, 3.9. |
| 17 | Șantiere închise | Utilizator *Administrator*; șantier închis cu marjă planificată 1.000 și finală 800. | Rând cu diferența −200; utilizatorul *Executor* nu vede dashboard-ul. |
| 18 | Încasat fără reconciliere | Factură 1.000; plată 1.000 fără reconciliere bancară (factura *În plată*). | Încasat 0 până la reconciliere; după reconciliere 1.000. |

## Maparea la testele automate

Fișier: `tests/test_portfolio_report.py` (`post_install`).

| Test | Scenariu |
|------|----------|
| `test_main_tasks_only_and_positive_costs` | 3 |
| `test_cost_ahead_of_progress_is_risk` | 4 |
| `test_paid_and_unpaid_from_invoices` | 5 |
| `test_project_without_figures_is_on_track` | nivel *În grafic* fără date |
| `test_product_profitability_by_parent_product` | 7 |
| `test_cash_report_planned_invoiced_paid` | 12 |
| `test_material_report_status_and_values` | 13 |
| `test_archived_site_is_closed_without_risk` | 15 |

Scenariul 6 e acoperit de extensia din `construction_site_dashboard_work_statement`.
Starea *În garanție*, costul după recepție și expirarea garanției sunt testate în
`construction_site_dashboard_closing/tests/test_site_state.py`; reținerile în
`construction_site_dashboard_guarantee/tests/test_guarantee.py`.
Fișierele JSON ale dashboard-urilor sunt validate de Odoo la instalarea în modul test
(meniuri, modele, câmpuri).

Rulare:

```bash
odoo-bin -d <db> -u construction_site_dashboard --test-tags /construction_site_dashboard --stop-after-init
```
