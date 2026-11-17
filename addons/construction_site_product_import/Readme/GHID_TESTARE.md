# Ghid de testare — Import plan de șantier din Excel

## 1. Rularea testelor automate

```bash
odoo -d <baza> -u construction_site_product_import \
     --test-enable --test-tags /construction_site_product_import --stop-after-init
```

Teste: `construction_site_product_import/tests/`
- `test_outline_reader.py` — gramatica fișierului, pe rânduri simple, fără scriere în baza de date
- `test_outline_import.py` — ce se scrie efectiv, și ce se întâmplă la al doilea import

Testele construiesc fișierele `.xlsx` cu `openpyxl` în `self.workbook(rows)`,
deci scrierea și citirea workbook-ului sunt acoperite, nu doar parsarea.

Blocurile de manoperă, utilaje, subcontractări și transport sunt testate în
baza de date doar dacă modulele lor sunt instalate; testul care verifică mesajul
„modulul nu este instalat" se auto-exclude (`skipTest`) când modulul respectiv
există.

## 2. Scenarii manuale

### S2 — Import pe proiect: arborele de sarcini
Fișier:
```
Fundatie
        Produse     Beton C25/30    120
                    Fier beton      4500
        Cofraje
                    Produse         Fier beton   40
Structura
        Produse     Beton C25/30    60
```
**Aștept:** `Fundatie` și `Structura` sarcini principale; `Cofraje` sub-sarcină a
lui `Fundatie`; liniile de produse pe sarcina corectă, cu cantitățile din fișier.

*Automat:* `test_import_on_a_project_builds_the_tree_of_tasks`

### S3 — Reimportul aceluiași fișier nu duplică
1. Importă fișierul din S2.
2. Importă exact același fișier din nou.

**Aștept:** notificarea arată `0 create` pentru sarcini (toate existau deja) și
`0 create, N actualizate` pentru linii;
`Fundatie` are tot o singură linie de `Beton C25/30`, cu 120; există o singură
sub-sarcină `Cofraje`.

*Automat:* `test_a_second_import_updates_and_does_not_duplicate`

### S4 — Revizia devizului
1. Importă S2.
2. În fișier, schimbă 120 în 150 la `Beton C25/30`; adaugă un bloc `Utilaje` sub
   `Structura`.
3. Importă din nou.

**Aștept:** cantitatea devine 150 (nu 270); linia de utilaj apare pe `Structura`;
nimic nu se șterge.

*Automat:* `test_a_revised_quantity_replaces_the_planned_one`

### S5 — Aceeași resursă de două ori pe o sarcină
```
Fundatie
        Produse     Beton C25/30    120
                    Beton C25/30    30
```
**Aștept:** o singură linie, 150. La reimport, tot 150.

*Automat:* `test_a_product_listed_twice_is_planned_once_for_the_total`

### S5b — O resursă are patru coloane și nimic mai mult
Importă un fișier scris după versiunea anterioară a formatului, cu o coloană de
descriere după dată.

**Aștept:** importul reușește; cantitatea, costul și data intră; descrierea este
ignorată.

*Automat:* `test_a_resource_is_four_columns_and_no_more`,
`test_columns_beyond_the_date_are_ignored`

### S5c — Data planificată a unei linii
```
Fundatie
        Produse     Beton C25/30    120    310    2026-03-01
        Angajati    Ion Popescu     80     26     2026-03-04
        Utilaje     Macara turn     24     180
        Transport   B 100 ABC       600    1.4    2026-03-06
```
**Aștept:** *Dată livrare planificată* pe linia de material este `01.03.2026`,
iar `Planned Date` pe manoperă `04.03.2026` și pe transport `06.03.2026`.
Utilajul, fără dată în fișier, o ia de la sarcină.

Apoi schimbă data materialului în `2026-04-15` și reimportă: linia rămâne una
singură, cu data nouă. Șterge apoi coloana de dată și reimportă din nou:
`15.04.2026` **rămâne** — o celulă goală nu șterge data.

Scrie în final o dată și în dreptul unei subcontractări: importul reușește, dar
notificarea spune „Planned dates ignored: 1" — liniile de subcontractare se
datează din sarcină.

*Automat:* `test_the_planned_date_of_a_line_is_imported`,
`test_a_planned_date_is_read_without_a_cost_beside_it`,
`test_a_revised_planned_date_reaches_a_line_that_already_existed`,
`test_an_empty_date_column_leaves_the_stored_date_alone`,
`test_a_line_takes_its_planned_date_from_the_task` (sarcina 02.03.2027 → linia și
costul ei în cash flow pe 02.03.2027, nu pe ziua importului),
`test_the_flat_template_plans_on_the_task_day` (la fel pentru șablonul plat)

### S5e — Data planificată deosebește liniile
```
Fundatie
        Produse     Beton C25/30    120    320    2026-03-01
                    Beton C25/30    40     320    2026-04-15
                    Beton C25/30    60     320    2026-05-18
                    Beton C25/30    30     320    2026-03-01
```
**Aștept:** **trei** linii — `01.03` cu 150 (120 + 30), `15.04` cu 40, `18.05`
cu 60. Același material livrat la trei date sunt trei livrări, nu una cu
cantitatea totală.

Apoi:
1. Reimportă același fișier → tot trei linii, nimic creat.
2. Schimbă `2026-03-01` în `2026-06-01` pe primul rând și reimportă → apare o
   linie **nouă**, cea veche rămâne. Data identifică linia, deci importul nu
   poate deosebi o mutare de o livrare în plus.
3. Șterge coloana de dată și reimportă → liniile existente se actualizează,
   datele stocate rămân.

*Automat:* `test_one_material_on_three_dates_is_three_lines`,
`test_re_importing_dated_lines_changes_nothing`,
`test_rows_on_the_same_date_are_one_plan`,
`test_another_date_plans_a_second_line`,
`test_an_empty_date_column_leaves_the_stored_date_alone`

### S6 — Potrivirea produselor
1. Pune referința internă `BET-2530` pe un produs; scrie `BET-2530` în fișier.
2. Scrie un nume care nu există, ex. `Aditiv plastifiant`.
3. Creează o mapare în `construction.product.mapper` pentru o denumire de client.

**Aștept:** (1) se folosește produsul existent; (2) importul se oprește cu un
mesaj care numește rândul — nu se creează produse; (3) maparea învățată este
respectată.

*Automat:* `test_a_product_is_found_by_its_internal_reference`,
`test_a_product_that_is_not_in_the_catalogue_is_refused`,
`test_a_product_is_found_through_a_learned_mapping`

### S6b — Nu se creează ce există deja
1. Ai în catalog `BETON C25/30`; importă un fișier care scrie `beton c25/30`.
2. Arhivează un produs și importă un fișier care îl numește.
3. Creează o mapare în `construction.product.mapper` și importă denumirea de client, cu **fișierul plat**.

**Aștept:** (1) se folosește produsul existent, catalogul nu crește; (2) eroare
care spune că produsul e arhivat; (3) maparea e respectată și pe calea plată.
Nimic nu se creează niciodată în catalog.

*Automat:* `test_a_product_is_matched_regardless_of_case`,
`test_an_archived_product_is_reported_not_duplicated`,
`test_the_flat_template_matches_the_same_way`,
`test_a_product_is_matched_by_a_learned_mapping_on_the_flat_path`

### S6c — Nimic nu se creează în afară de sarcini
Importă un fișier cu o denumire de produs, de angajat, de utilaj și de vehicul
care nu există.

**Aștept:** patru erori distincte, fiecare cu numărul rândului; catalogul, HR-ul,
Mentenanța și Parcul auto rămân neschimbate. Sarcinile și sub-sarcinile **se
creează** — ele sunt structura planului.

*Automat:* `test_a_product_that_is_not_in_the_catalogue_is_refused`

### S6d — Majuscule, diacritice, referință, PIN
1. `BETON C25/30 ARMATURA` în fișier, `Beton C25/30 armătură` în catalog — și invers.
2. `Fundatie radier` în fișier, `Fundație radier` ca sarcină existentă.
3. Referința internă a unui produs, scrisă cu litere mici.
4. PIN-ul unui angajat în blocul `Angajati`.

**Aștept:** toate se potrivesc; nimic nu se duplică.

5. `caramida` în fișier, iar în catalog `Caramida` **și** `Caramida rosie`.
6. `caramida` în fișier, iar în catalog `Caramida` **și** `Cărămidă`.

**Aștept:** (5) se ia `Caramida` — potrivirea este pe tot numele, deci
`Caramida rosie` nu intră în discuție; (6) eroare care le numește pe amândouă,
fiindcă a ghici ar planifica pe cea greșită. Scrierea exactă sau referința
internă rezolvă cazul (6).

*Automat:* `test_a_name_is_matched_regardless_of_case_and_diacritics`,
`test_a_task_is_matched_regardless_of_diacritics`,
`test_a_product_is_found_by_its_internal_reference`,
`test_an_employee_is_matched_by_pin`,
`test_a_longer_name_is_not_matched`,
`test_two_names_that_fold_alike_are_refused`,
`test_an_exact_name_wins_over_an_ambiguity`

### S6e — Termenul sarcinii
Scrie o dată lângă numele sarcinii; apoi un nume în loc de dată.

**Aștept:** data devine termenul sarcinii (și pe una existentă, la reimport);
un nume rămâne sub-sarcină.

*Automat:* `test_the_deadline_next_to_a_task_is_imported`,
`test_a_revised_deadline_reaches_a_task_that_already_existed`,
`test_a_name_next_to_a_task_is_still_a_subtask`

### S7 — Sarcină regăsită după referință internă
1. Creează manual o sarcină `Fundatie radier` cu referința `F-01`.
2. Importă un fișier care numește sarcina `F-01`.

**Aștept:** liniile intră pe sarcina existentă; nu se creează o sarcină „F-01".

*Automat:* `test_a_task_is_matched_by_its_internal_reference_too`

### S8 — Costul unitar planificat
1. Pe proiect **fără** *Editare prețuri*, importă `Beton C25/30 | 10 | 320`.
2. Bifează *Editare prețuri* și reimportă același fișier.
3. Reimportă cu costul șters, apoi cu `0` pe coloana de cost.

**Aștept:** (1) și (2) costul unitar planificat este `320`, iar costul planificat
`-3200` — bifa nu mai schimbă nimic pentru import; (3) de fiecare dată linia
revine la prețul de cost al produsului (`300` → `-3000`), fără să se dubleze.

Repetă pentru celelalte blocuri: `Angajati` (cost orar), `Utilaje` (cost pe oră),
`Transport` (cost pe km), `Subcontractari` (cost unitar, inclusiv cu zecimale —
`7.8` trebuie să rămână `7,8`, nu `8`).

*Automat:* `test_the_planned_cost_is_kept_when_the_project_plans_prices`,
`test_the_planned_cost_is_kept_without_edit_prices_too`,
`test_an_empty_cost_is_left_to_the_product`,
`test_a_cost_of_zero_is_left_to_the_product`,
`test_a_revised_cost_replaces_the_planned_one`,
`test_a_cost_that_is_no_longer_named_goes_back_to_the_product`,
`test_a_cost_of_zero_names_no_price_either`

### S9 — Import pe o singură sarcină
Pe o sarcină, fișier care începe direct cu resurse:
```
Produse     Beton C25/30    120
Cofraje
            Produse         Fier beton   40
```
**Aștept:** materialele intră pe sarcina curentă; `Cofraje` devine sub-sarcina
ei.

*Automat:* `test_import_on_a_task_plans_it_and_its_subtasks`

### S10 — Același fișier importat pe proiect este refuzat
Importă fișierul din S9 **pe proiect**.

**Aștept:** eroare care spune că fișierul începe cu un bloc înainte de a numi o
sarcină, și că pe proiect sarcina se scrie în coloana A.

*Automat:* `test_a_block_before_any_task_is_refused_on_a_project`

### S11 — Toate tipurile de resurse
Cu toate modulele de plan instalate, importă un fișier cu blocurile `Produse`,
`Angajati` (o dată un departament, o dată un angajat), `Utilaje`,
`Subcontractari`, `Transport`.

**Aștept:** linii pe `Produse`, `Manoperă` (una cu departament, una cu angajat),
`Utilaje`, `Subcontractări`, `Transport`; orele/km și costurile unitare din
fișier.

### S12 — Bloc pentru un modul neinstalat
Dezinstalează `construction_site_transport_plan_import` și importă un fișier cu
bloc `Transport`.

**Aștept:** eroare cu rândul, coloana și numele blocului, spunând că modulul nu
este instalat. Nimic nu se scrie.

*Automat:* `test_a_block_no_module_plans_is_reported` (reader și ORM)

### S13 — Nume de resursă care nu se potrivesc
Câte un import cu: un angajat inexistent, un utilaj inexistent, un vehicul
inexistent.

**Aștept:** trei erori distincte, fiecare cu numărul rândului și cu ce trebuie
făcut. Nimic nu se scrie (fără import parțial).

### S14 — Erori de conținut
- text în coloana de cantitate;
- text în coloana de cost;
- rând marcat `Sarcina` fără nume;
- fișier gol;
- fișier `.csv` sau `.ods`.

**Aștept:** mesaje care numesc rândul și coloana; pentru fișierul greșit, mesajul
că se acceptă doar `.xls`/`.xlsx`.

*Automat:* `test_a_quantity_that_is_not_a_number_names_its_row`,
`test_an_empty_sheet_is_reported`, `test_an_empty_upload_is_refused`

### S15 — Fișierul plat vechi funcționează în continuare
1. Pe proiect (cu sarcina existentă), importă `Produs | Task | Cantitate`.
2. Pe sarcină, importă același format cu coloana Task goală.
3. Cu modulele de manoperă și utilaje instalate, importă fișierul plat cu
   coloanele de ore și cost/oră.

**Aștept:** comportamentul de dinainte, neschimbat, inclusiv orele de manoperă și
utilaj din fișierul plat.

*Automat:* `test_the_flat_template_still_imports_on_a_project`,
`test_the_flat_template_still_imports_on_a_task`

### S16 — Structura fișierului, cazuri de margine
| Fișier | Aștept |
|---|---|
| `Fundatie \| Produse \| Beton \| 10 \| 300` (tot pe un rând) | o sarcină, un bloc, o resursă |
| `Task \| Produse` | o sarcină numită „Produse", fără bloc |
| o singură celulă `task` în coloana A | o sarcină numită „task" |
| `task2 \| task` | `task2` sarcină, `task` sub-sarcina ei |
| bloc scris la nivelul unei sub-sarcini | blocul aparține sarcinii părinte |
| rând de legendă păstrat în fișier | ignorat |
| coloane în plus după cost (dată, descriere) | ignorate, restul se importă |
| celulă de cost goală | costul stocat rămâne neatins (nu devine zero) |

*Automat:* toate în `test_outline_reader.py`

### S17 — Blocurile importate devin vizibile
Importă un fișier cu blocuri pe o sarcină nouă.

**Aștept:** pe formularul sarcinii, bifa fiecărui bloc care a primit linii este
pusă (Produse, Angajați, Utilaje, Subcontractări, Transport) și liniile se văd.
O sarcină pe care fișierul doar o numește, fără resurse, rămâne nebifată.

*Automat:* `test_the_imported_block_is_made_visible`,
`test_a_task_that_received_nothing_is_left_alone`,
`test_the_flat_template_also_reveals_what_it_imported`

### S18 — Vizibilitatea butoanelor
| Situație | Aștept |
|---|---|
| proiect nebifat ca șantier | câmpul și butoanele nu apar |
| sarcină de nivel superior | apar, în grupul *Construction* |
| sub-sarcină | **apar** (formatul planifică sub-sarcini, deci se poate importa și pe una) |
| sarcină cu aprovizionări lansate | nu apar |
| sarcină fără bifa *Produse* | controalele **apar** (nu sunt pe tab-ul ascuns), iar după import bifa se pune și tab-ul *Produse* devine vizibil |

## 3. Verificări de regresie recomandate

- Aprovizionarea (`project.site.procurement`) își păstrează propriul import XLS,
  cu potrivirea în dicționarul de mapări — nu a fost atinsă.
- `project_import_timesheets` folosește propriul `parse_xls_data` — neatins.
- Formularul liniei de produs: `Planned Cost` se poate edita când proiectul are
  *Editare prețuri* (efectul `readonly=False` adăugat în `construction_site`).
- Formularul de proiect: câmpurile de după *Metodă de facturare* stau în coloana
  corectă. Câmpul de import și cele două butoane ale lui ocupă **un** rând al
  grupului (`label` + `div.o_row`); un buton lăsat liber într-un `group` ia o
  celulă și decalează tot ce urmează.
