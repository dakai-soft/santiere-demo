# Construction Site – Deviz & Situații de Lucrări

Adaugă două documente specifice construcțiilor din România peste suita
`construction_site`, generate din planificarea de resurse existentă pe
task-uri (materiale, manoperă, utilaj, transport, subcontractare).

## Documente

### Deviz de lucrări (`construction.deviz`)
Ofertă/antemăsurătoare valorică, generabilă **pe întreg proiectul sau pe o
selecție de task-uri**, păstrând aceeași structură ca task-urile. Grupare pe
categorii M / m / U / t + subcontractare, cu subtotaluri și total general.
Flux: `draft → confirmed → cancel`.

### Situație de lucrări (`construction.work.statement`)
Decont **periodic și cumulativ** legat de un deviz confirmat, la nivel de
proiect. Fiecare situație arată, pe articol: cantitatea contractată, executat
anterior, executat în perioadă, cumulat și rest de executat, cu valorile
aferente. Cumulatul se calculează automat din situațiile anterioare.

Flux de aprobare pe **trei niveluri** (Legea 10/1995):
`draft → confirmat (constructor) → verificat (diriginte de șantier) →
aprobat (beneficiar)`, cu utilizatori și date de semnare consemnate și tipărite
în PDF.

## Decont & facturare (complementar, nu concurent)
Situația de lucrări este **baza de facturare**. Dintr-o situație verificată/
aprobată se generează un **decont** — reutilizând modelul existent
`project.site.invoice` din `construction_site` (care *este* „decontul"
suitei) — cu o linie per sarcină, valorizată la **suma executată în perioadă**.
Decontul generează apoi factura client (`account.move`).

Astfel situația (măsurătoare fizică + valorică, verificată de diriginte) și
decontul (facturare pe sume/sarcină) sunt **complementare**: baza curge dinspre
situație spre decont.

**Valori editabile, reconciliere tolerantă (nu 1:1 forțat).** Decontul are linii
editabile pe sarcină (`construction.decont.line`): `statement_amount` (valoarea
din situație, referință) și `amount` (**valoarea decontată, editabilă manual** —
rotunjiri, decontare parțială, valoare pusă de mână). Situația însăși e
editabilă în starea Draft (cantități/prețuri). Diferențele deviz↔situație↔decont
sunt **afișate, nu blocate** (`amount_decont_diff` pe decont,
`amount_reconcile_diff` pe situație) — conceptual 1:1, dar tolerate în practică.
Butonul „Reset din Situație" re-preia valorile inițiale. Pe fiecare sarcină se ține evidența (`project.task`):
`deviz_contracted_amount` (contractat din deviz), `ws_invoiced_amount`
(facturat) și **`remaining_to_invoice`** (rest de facturat), ca în
`project_management`. Situația expune `amount_invoiced` și
`amount_reconcile_diff` pentru **reconcilierea** valorii decontului cu valoarea
situației.

### Deschis pentru Client & Furnizor
Direcția (venit/cost) e izolată printr-un singur `settlement_type` + seam-uri
(`_get_move_type`, `_get_line_taxes`, `_get_invoice_partner`, `_get_currency`,
`_get_flow`) pe `project.site.invoice`. Se livrează **doar Client** acum;
adăugarea „Furnizor" (notă de cost / factură SPV) e aditivă — o valoare în
`_selection_settlement_type` + ramurile de cost în seam-uri, fără rescriere.

### Migrare
La instalare (`post_init_hook`) și la upgrade (`migrations/19.0.2.0.0/`),
deconturile existente (`project.site.invoice`) primesc explicit
`settlement_type = 'client'`.

## Utilizare
- Din formularul de proiect: butoanele *Devize* / *Situații*, vizibile doar echipei de
  șantier (`construction_site.group_construction_employee` și grupurile care îl
  moștenesc), ca ACL-ul de citire; ceilalți utilizatori de proiect deschid formularul
  fără ele (`tests/test_access_rights.py`).
- Meniu: **Construction Site → Devize** (Devize, Situații de Lucrări,
  Generează Deviz).
- Completare/extragere prin wizard; ambele documente se descarcă ca **PDF
  QWeb** (situația de lucrări în format landscape).

## Cadru legal de referință
- **HG 907/2016** – structura devizului (capitole/articole, categorii de
  resurse).
- **Legea 10/1995** – verificarea și confirmarea situațiilor de lucrări de
  către dirigintele de șantier; decontarea pe cantități efectiv executate.

## Integrare cu `project_cash_flow`
Documentele **nu dublează** logica de buget: sunt conduse de liniile
`project.cashflow.budget.line` (modulul original `project_cash_flow`). Devizul
agregă liniile de buget de tip cheltuială ale task-urilor, refolosind
`category` și legând fiecare linie prin `budget_line_id` pentru trasabilitate;
cantitatea, U.M. și prețul unitar sunt îmbogățite din linia-sursă de resursă
legată de linia de buget (`task_product_id`, `employee_id`, `equipment_id`,
`transport_id`, `subcontracting_id`). Liniile de buget manuale (ex. categoria
`Altele`) sunt incluse automat, valorizate la suma planificată.

## Dependențe
`construction_site`, `project_cash_flow`. Câmpurile inverse de pe linia de
buget sunt citite defensiv, deci modulul acoperă doar tipurile de resurse
prezente în instalare, fără a impune instalarea tuturor bridge-urilor.
