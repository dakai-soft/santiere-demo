# Ghid de testare — Cash Flow pe Proiect

## Rulare automată

```
odoo -d <bd> -u project_cash_flow --test-enable --test-tags /project_cash_flow --stop-after-init
```

Testele de plătit și de categorie din documente sunt în `project_cost_report`
(`--test-tags /project_cost_report`).

## Scenarii manuale

Premise: un proiect cu cont analitic și **Cash Flow Display** bifat; un furnizor; utilizator cu
drepturi de proiect și de facturare.

| # | Scenariu | Pași | Rezultat așteptat | Test automat |
|---|---|---|---|---|
| 1 | Linie de buget în raport | Pe proiect, *Cash Flow Planning*: linie *Expense*, *Equipment*, 900, 30.04 | Raport → rând *Expense / Equipment*, Planned 900, Document Type *Budget Line* | `test_cash_flow_document.test_timesheet_and_planned_rows` |
| 2 | Etapa creează încasarea | Etapă cu termen 30.06 | Rând *Income*, Document Type *Milestone* | idem |
| 3 | Pontajul e manoperă | Pontaj 2 h pe o sarcină, angajat cu cost orar 50 | Rând *Expense / Labor*, Invoiced −100, Document Type *Timesheet*, angajatul și sarcina completate | `test_cash_flow_category.test_timesheet_is_labor`, `test_cash_flow_document.test_timesheet_and_planned_rows` |
| 4 | Factura de furnizor își arată documentul | Factură furnizor 500, distribuție pe proiect, postată | Rând *Expense*, Document = numărul facturii, Partner = furnizorul; ↗ deschide factura | `test_vendor_bill_row_points_to_its_document` |
| 5 | Factură și storno către client | Factură client 800, storno 100 | Factura → *Income / Customer Invoice*; stornoul → *Expense / Customer Credit Note* | `test_customer_documents` |
| 6 | Maparea pe cont, și retroactiv | Factură pe contul de chirii, apoi contul primește *Equipment* | Factura trece singură la *Equipment* | `test_account_mapping_reaches_report` |
| 7 | Categoria produsului bate contul | Categoria părinte a produsului: *Materials*; contul: *Equipment* | Rândul e *Materials* | `test_product_category_beats_account` |
| 8 | Corecția manuală | Pe linia facturii, Categorie Cash Flow = *Subcontractors* | Rândul e *Subcontractors* | `test_manual_correction` |
| 9 | Linie analitică fără notă | Linie analitică manuală −30 pe contul proiectului | *Expense / Other*, Document Type *Analytic Line* | `test_cash_flow_category.test_unlinked_line_is_other` |
| 10 | Moneda proiectului | Proiect în EUR, companie în RON, factură în EUR | Facturatul în EUR, exact cât pe factură | `test_cash_flow_currency.*` |
| 11 | De la total la document | Pivot → *Expense* → *Equipment* → grupare *Document* | Fiecare factură de chirie pe rândul ei; din listă, ↗ deschide factura | — (verificare de interfață) |
| 12 | Linie de buget din sarcină | Adaugă o linie din fișa sarcinii | Linia **nu** apare în raport (limită documentată) | — |

## Ce nu e acoperit automat

- interfața pivotului (grupările din antet, butonul ↗ din listă);
- cronul de recalculare a totalurilor stocate pe proiect.

## 19.0.1.2.0

| Scenariu | Rezultat așteptat | Test |
|---|---|---|
| Venit 5 000 și cheltuială 1 200 pe buget | planned +5 000 / −1 200; sold 3 800 | `test_cash_flow_report_core.py::test_01_planned_sign_comes_from_type` |
| Factură client 800, notă de credit 100, factură furnizor 300 | in +800, in −100, out −300 | `test_02_flow_type_comes_from_the_document` |
| Două proiecte pe același cont analitic | factura nu apare la niciunul; pontajul merge la proiectul lui | `test_03_shared_analytic_account_is_not_duplicated` |
| Factură 1 000, plată 400 la 15.04 | rândul facturii paid 0; rând Payment 400 la 15.04 | `test_04_paid_on_the_payment_date` |
| Utilizator al altei companii | nu vede nimic | `test_05_other_company_sees_nothing` |
| Utilizator de proiect, pontajul altcuiva | nu îl vede | `test_06_timesheet_cost_only_for_its_user_or_approver` |
| Măsurile forecast/cash | există, 0 | `test_07_extension_measures_exist_and_are_zero` |
| Linie de buget salvată | totalul o vede fără flush | `test_08_budget_line_shows_without_flush` |
| Sumă negativă, linie din sarcină, total pe sarcină, moneda păstrată, categoria manuală | vezi testele | `test_cash_flow_core_models.py` (9 teste) |
| Factură 1 000 compensată cu notă de credit 300, apoi plată 700 | compensarea nu e plată; un singur rând Payment 700; helper-ul dă 700 | `test_09_credit_note_reconciliation_is_not_money` |
| Încasare 600 și plată 400 | pe proiect: Încasat 600, Plătit 400 | `test_10_project_paid_totals` |

## Clasificarea după document (`test_cash_flow_classification.py`)

Proiect în RON; fiecare scenariu verifică **și** totalurile stocate pe proiect
(*Invoiced Revenue* / *Invoiced Expense*, după **Refresh**), **și** raportul.

| # | Scenariu | Rezultat așteptat | Test |
|---|---|---|---|
| C1 | Avans 40, apoi factura finală (100 și deducerea −40) | venit **100**, cheltuială **0**; deducerea e rând *Income* −40 | `test_down_payment_and_final_invoice` |
| C2 | Factură client 1 000 + notă de credit 300 | venit **700**; nota e *Income* −300, *Customer Credit Note* | `test_customer_credit_note_reduces_revenue` |
| C3 | Factură furnizor 500 + rambursare 100 | cheltuială **−400**; rambursarea e *Expense* +100, *Vendor Refund* | `test_vendor_bill_and_refund` |
| C4 | Chitanță client 80, chitanță furnizor 30 | venit **80**, cheltuială **−30** | `test_receipts` |
| C5 | Pontaj 3 h × 50 | cheltuială **−150**, categoria *Labor* | `test_timesheet_is_expense` |
| C6 | Pontaj 2 h × 50 + factură furnizor 500 | *Labor* **−100**, *Other* **−500** | `test_category_from_the_document` |
| C7 | Notă contabilă: credit 50 pe cont de cheltuieli, debit 20 pe cont de venit; linii manuale +30 / −10 | venit **10**, cheltuială **+40** | `test_entries_by_general_account_then_sign` |
| C8 | Notă contabilă: credit 25 pe un cont *Other Expenses* | cheltuială **+25** (nu venit) | `test_other_expense_account` |
