# Ghid de dezvoltare — Cash Flow pe Proiect

## 1. Arhitectură

```
project.cashflow.budget.line ─────────┐  (planificat)
project.milestone ── create() ─► linie │
                                       ├─► project.cash.flow.report  (view SQL, _auto = False)
account.analytic.line ─────────────────┤  (realizat: facturat + plătit)
  └─ move_line_id ─► account.move.line │
        cashflow_category ─────────────┘  (categoria realizatului)
```

| Model | Rol |
|---|---|
| `project.cashflow.budget.line` | planul: `name`, `project_id`, `task_id`, `milestone_id`, `date`, `category`, `amount`, `type` (`income`/`expense`) |
| `project.milestone` (ext.) | la `create()`, o linie `income` / `other`: subtotalul liniei de vânzare × `quantity_percentage`, convertit la data comenzii |
| `project.project` (ext.) | `invoiced_revenue` / `invoiced_expense` **stocate**, recalculate de cron; `total_planned_*` citite din raport |
| `account.account`, `product.category` (ext.) | `cashflow_category` — maparea |
| `account.move.line` (ext.) | `cashflow_category`: calculat, stocat, `readonly=False`, `compute_sudo` (implicit pentru stocate) |
| `project.cash.flow.report` | view SQL, recreat în `init()` |

Selecția de categorii are o singură sursă: `project_budget_line.cashflow_categories(model)`
oglindește câmpul `category` al liniei de buget, deci un `selection_add` acolo ajunge pe cont,
pe categoria de produs, pe linia facturii și în raport.

## 2. Raportul: patru ramuri, `UNION ALL`

`_query_parts()`:

| Ramură | Sursă | `id` | Planned | Invoiced | Paid | Data | Categoria | Document |
|---|---|---|---|---|---|---|---|---|
| `_select_in` | linii de buget `income` | `bl.id*10+1` | `bl.amount` | 0 | 0 | `bl.date` | `bl.category` | `_planned_document_sql()` |
| `_select_out` | linii de buget `expense` | `bl.id*10+2` | `bl.amount` (pozitiv) | 0 | 0 | `bl.date` | `bl.category` | idem |
| `_select_invoiced('in', '>', 3)` | `aal.amount > 0` | `aal.id*10+3` | 0 | `_invoiced_amount_sql()` | `_paid_amount_sql()` | `aal.date` | `_invoiced_category_sql()` | `_document_type_sql()` |
| `_select_invoiced('out', '<', 4)` | `aal.amount < 0` | `aal.id*10+4` | 0 | idem (negativ) | idem | `aal.date` | idem | idem |

Realizatul: `account_analytic_line aal JOIN project_project p ON aal.account_id = p.account_id`
(coloana planului „Project"), `LEFT JOIN account_move_line aml`, `LEFT JOIN account_move am`,
`JOIN res_company c`. Liniile repartizate doar pe alte planuri (`x_plan<id>_id`) nu intră.

### 2.1. Suma (`_invoiced_amount_sql`)

1. documentul e în moneda proiectului → `aal.amount * aml.amount_currency / aml.balance`;
2. moneda liniei analitice (a companiei) e moneda proiectului → `aal.amount`;
3. altfel, conversie la cursul din data liniei (`_rate_sql`: compania rădăcină, apoi global).

Aceeași regulă e în Python, `project.project._analytic_amount_in_currency` — țineți-le sincronizate.

### 2.2. Plătitul (`_paid_amount_sql`)

Aici `0.0`. `project_cost_report` îl suprascrie: pentru `am.state = 'posted'` și facturi / stornouri,
`invoiced × (amount_total − amount_residual) / amount_total`. Consecințe:

- plătitul stă pe rândul liniei analitice, deci la **data facturii**, nu a plății;
- reținerea de garanție (linie negativă fără analitic) scade `amount_total`, nu și facturatul:
  o factură achitată integral apare plătită la valoarea brută;
- fără notă contabilă pentru plată (jurnal de bancă fără conturi de tranzit, în Odoo 19),
  `amount_residual` nu scade și plătitul rămâne 0.

### 2.3. Categoria (`_invoiced_category_sql`)

```sql
CASE
    WHEN aml.cashflow_category IS NOT NULL THEN aml.cashflow_category
    WHEN aal.project_id IS NOT NULL AND aal.move_line_id IS NULL THEN 'labor'
    ELSE 'other'
END
```

### 2.4. Documentul

| Câmp | Planificat | Realizat |
|---|---|---|
| `document_type` | `milestone` dacă linia are etapă, altfel `budget_line` | din `am.move_type`: `customer_invoice` (și `out_receipt`), `customer_refund`, `vendor_bill` (și `in_receipt`), `vendor_refund`; alt `am` → `journal_entry`; fără `am`: `timesheet` (are proiect) sau `analytic` |
| `document` | `bl.name` | `COALESCE(am.name, aal.name)` |
| `partner_id` | — | `COALESCE(aal.partner_id, am.partner_id)` |
| `task_id` | `bl.task_id` | `aal.task_id` |
| `employee_id` | — | `aal.employee_id` |
| legături | `budget_line_id`, `milestone_id` | `move_id`, `analytic_line_id` |

`action_open_document()` deschide `move_id`, altfel `budget_line_id`, altfel `analytic_line_id`.

## 3. Categoria liniei de factură

`account.move.line._compute_cashflow_category`, pe liniile `display_type == 'product'`:

1. categoria produsului, urcând pe `parent_id` până la prima completată;
2. altfel `account_id.cashflow_category`;
3. altfel `False` (raportul o tratează ca `other`).

Dependențe: `display_type`, `account_id.cashflow_category`, `product_id.categ_id.cashflow_category`,
`product_id.categ_id.parent_id.cashflow_category`. Maparea schimbată recalculează liniile postate
(recalcularea scrie prin ORM-ul intern, fără verificările de pe facturile postate).

> Limită: dependența urcă un singur nivel în ierarhia categoriilor de produs. O mapare pusă pe
> bunicul categoriei se aplică liniilor noi; pe cele existente le recalculează o schimbare de
> produs, de cont sau de mapare pe nivelurile urmărite.

### Punct de extensie: legătura explicită

Un modul care știe ce document stă în spatele facturii suprascrie compute-ul și scrie după
`super()` — legătura explicită bate maparea:

```python
@api.depends('move_id.<legătura>')
def _compute_cashflow_category(self):
    super()._compute_cashflow_category()
    for line in self.filtered(lambda l: l.display_type == 'product'):
        category = line._cashflow_category_from_<documentul_tău>()
        if category:
            line.cashflow_category = category
```

Dependențele se cumulează pe MRO. Implementarea de referință e în `project_cost_report`
(decontul de subcontractor, tipul referatului).

## 4. Alte puncte de extensie ale raportului

| Metodă | Pentru |
|---|---|
| `_invoiced_category_sql()` | o regulă de categorie care nu poate sta pe linia facturii (ex. linii analitice manuale) |
| `_paid_amount_sql()` | alt calcul al plătitului (are `aml`, `am`) |
| `_document_type_sql()` | tipuri noi de document |
| `_planned_document_sql()` | alte legături pe rândurile planificate |
| `_join_invoiced()` | joinuri suplimentare pentru ramurile de realizat |

Orice coloană nouă trebuie adăugată în **toate** cele patru ramuri, în aceeași poziție.

## 5. Totalurile de pe proiect

- `total_planned_revenue` / `total_planned_expense`: `read_group` pe raport, după `flow_type`.
- `invoiced_revenue` / `invoiced_expense`: stocate, scrise de `compute_invoiced_*` (Python, cu
  procentul din cheia compusă a distribuției), din butonul de pe proiect sau din cronul
  `project_cash_flow.ir_cron_refresh_invoiced_amounts`. Sensul liniei îl dă
  `project.project._analytic_flow_type(line)`, aceeași regulă ca `_flow_type_sql` din raport
  (document, apoi grupul contului, apoi semnul): totalurile de pe proiect și raportul dau aceleași
  cifre. `project_fitout_budget` le folosește ca
  „cheltuit".

## 6. Decizii și limite cunoscute

| Ce | De ce / efect |
|---|---|
| Plățile planificate sunt pozitive, cele realizate negative | totalul pivotului pe *Planned* adună încasările cu plățile; pe *Invoiced* e un sold real |
| Sensul realizatului îl dă documentul, nu semnul | stornoul către client scade încasările; rambursarea furnizorului scade plățile |
| Linia etapei se creează doar la `create()` | modificările ulterioare ale etapei nu se propagă; sincronizarea e în `project_cash_flow_milestone` |
| Liniile de buget create din sarcină n-au proiect | raportul le ignoră (filtrează pe proiect) |
| Categoria e pe linia facturii, nu dedusă în SQL | excepțiile se corectează pe document și se văd acolo |

## 7. Teste

| Fișier | Ce acoperă |
|---|---|
| `test_cash_flow_category.py` | pontaj → `labor`; linie analitică fără notă → `other` |
| `test_cash_flow_currency.py` | conversia în moneda proiectului, etape în altă monedă |
| `test_cash_flow_classification.py` | sensul după document în raport și în totalurile proiectului: avans + finală, note de credit, rambursări, chitanțe, pontaj, note contabile pe cont de venit / cheltuială (inclusiv *Other Expenses*), linii manuale |
| `test_cash_flow_document.py` | documentul pe fiecare tip de rând, maparea pe cont (și după postare), categoria produsului (cu părinte) peste cont, corecția manuală, deschiderea documentului |

## 8. 19.0.1.2.0: nucleul armonizat (client +, furnizor −)

Puncte de extensie, nume fixate (folosite și de construction_site / Naiad):

| Metodă / câmp | Ce face |
|---|---|
| `_select_in` / `_select_out` | planificatul: `ABS(bl.amount)` / `-ABS(bl.amount)` |
| `_select_invoiced(flow_type, sign_operator=None, id_offset=3)` | realizatul unui sens; `sign_operator` rămâne în semnătură, nefolosit |
| `_invoiced_document_sql()` | cele 9 coloane de document ale realizatului, în ordinea `_planned_document_sql` |
| `_flow_type_sql()` | sensul după document: tipul notei (`out_*` → in, `in_*` → out), grupul contului (`income_*` / `expense_*`), apoi semnul; aliasuri `aal`, `aml`, `am`, `aa`; pereche Python: `project.project._analytic_flow_type` |
| `_project_attribution_sql(aal='aal')` | proiectul liniei: `aal.project_id`, altfel proiectul unic al contului, altfel NULL |
| `_join_project()` | `JOIN project_project p` pe atribuirea de mai sus |
| `_join_invoiced()` | `aml`, `am`, `aa` (cont), `c` (companie) |
| `_select_paid_by_date()` | un rând pe `account.partial.reconcile` al liniei de termen a facturii, datat cu contrapartida, `paid = invoiced × partial.amount / |amount_total_signed|` |
| `_paid_amount_sql()` | implicit `0.0`; o fracție pusă aici ar dubla plătitul |
| `_paid_counterpart_sql(move)` | ce e bani: contrapartida e o plată (`origin_payment_id`) sau o linie de extras (`statement_line_id`); compensările, notele de credit și diferențele de curs nu intră |
| `account.move._paid_by_payments_sql(move)` | cât s-a plătit din document (moneda documentului), după aceeași regulă, inclusiv plățile fără înregistrare; refolosit de dashboard-uri și de nevoia de achiziție |
| `project.project.total_paid_revenue` / `total_paid_expense` | încasat / plătit pe proiect, din rândurile de plată |
| `forecast`, `cash` | măsuri pentru extensii, `0.0` în toate părțile nucleului |
| `company_id` | pe raport (din proiect / linia analitică) și pe linia de buget (related, stocat), cu reguli multi-company |

UNION-ul are coloanele: id, date, project_id, currency_id, planned, invoiced, paid, forecast, cash,
company_id, flow_type, category, apoi cele 9 de document. O extensie care adaugă o parte respectă
ordinea.

Reguli (`security/project_cash_flow_rules.xml`): companie pe raport și pe linia de buget; rândurile
cu angajat vizibile utilizatorului de proiect doar pentru pontajele lui, tuturor pentru
`hr_timesheet.group_hr_timesheet_approver` și `project.group_project_manager`.

Migrare `19.0.1.2.0`: `ABS` pe toate sumele liniilor de buget, `type='expense'` unde lipsea,
`project_id` din sarcină, coloana `company_id` și `cashflow_category_manual` create în SQL (fără
recalcul ORM), apoi recalculul `total_planned_cost`.
