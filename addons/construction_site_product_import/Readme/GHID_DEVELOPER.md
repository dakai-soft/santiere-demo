# Ghid developer — Import plan de șantier din Excel

## 1. Arhitectură

Trei straturi, fiecare cu o singură responsabilitate:

| Fișier | Rol | Depinde de ORM |
|---|---|---|
| `models/xls_reader.py` | citește workbook-ul (`.xls` prin `xlrd`, `.xlsx` prin `openpyxl`) și normalizează celule: `as_text`, `to_float`, `to_date`, `normalize_label`, `read_rows`, `read_table` | doar `_` și `ValidationError` |
| `models/outline_reader.py` | transformă rândurile în arbore; nu știe nimic despre modele Odoo | doar `_` și `ValidationError` |
| `models/construction_import_mixin.py` | `construction.site.import.mixin` — rezolvă numele în înregistrări și scrie liniile | complet |

Mixin-ul este moștenit de `project.project`, `project.task` și de wizard-ul
`project.task.product.import`, deci toate trei punctele de intrare se comportă
identic.

## 2. Gramatica fișierului outline

`parse_outline(rows, aliases)` consumă fiecare rând **de la stânga la dreapta**
și întoarce `(tasks, sections)` — sarcinile de nivel superior și blocurile
apărute înainte de orice sarcină.

Reguli, în ordinea în care sunt aplicate pe un rând:

1. Rând complet gol → ignorat.
2. Toate celulele completate sunt etichete de coloană (`LEGEND_LABELS` ∪
   `TASK_KEYWORDS`) **și** sunt cel puțin două → rând de legendă, ignorat. Pragul
   de două celule este ce ține o singură celulă `task` în coloana A o *sarcină
   numită „task"*, cum arată exemplul din specificație.
3. Celula curentă este un cuvânt de bloc cunoscut și disponibil → deschide un
   bloc pentru sarcina care o cuprinde (cea mai adâncă sarcină deschisă cu
   adâncime strict mai mică). Restul rândului, dacă există, este **prima
   resursă** a blocului.
4. Prima celulă a rândului, cu un bloc deschis mai la stânga → **linie de
   resursă**.
5. Celula este un cuvânt de bloc cunoscut dar fără handler → `ValidationError`
   care numește modulul lipsă.
6. Altfel → **sarcină**. `TASK_KEYWORDS` în celulă preia numele din celula
   următoare, dacă acolo nu este un alt cuvânt-cheie; altfel numele este
   cuvântul însuși.

Adâncimea unei sarcini este **indexul coloanei** în care începe. `_enclosing_task`
scoate din stivă tot ce este la aceeași adâncime sau mai adânc, deci un bloc
scris la nivelul unei sub-sarcini revine la părintele ei.

Coloanele unei resurse sunt relative la **numele** ei, nu la cuvântul de bloc:
`+1` cantitate, `+2` cost unitar, `+3` data planificată. Ancorarea pe nume face
ca un rând indentat greșit să se citească totuși corect.

Patru coloane și nimic mai mult: o sarcină este un nume (opțional un termen), o
resursă este nume + cantitate + cost unitar + dată. Ce este mai la dreapta nu se
citește, deci un fișier scris după versiunea anterioară a formatului — care avea
și o coloană de descriere — se importă în continuare, fără ea.

O celulă de cost goală **sau pe `0`** nu este un preț: `has_cost` rămâne
`False`, nu se scrie nimic, și linia ia prețul unitar din resursă. La fel
`has_date` pentru dată — o coloană de dată lăsată goală la reimport păstrează
data planificată deja stocată.

O dată scrisă acolo unde se aștepta costul este mutată în poziția ei înainte de
citire: un cost nu arată niciodată ca o dată, deci fișierele care planifică o
dată fără cost nu trebuie să lase celula goală cu grijă.

### Recunoașterea formatului

`is_outline(rows)` decide între schema nouă și fișierul plat. Trei semnale, niciunul
posibil într-un fișier plat (unde coloana A este mereu numele produsului și
coloana C cantitatea):

- un rând care începe după coloana A;
- un cuvânt de bloc singur în coloana A, după rândul de antet;
- un cuvânt de bloc după coloana A urmat de un **nume**, nu de un număr (forma
  compactă, tot pe un rând). Într-un fișier plat celula de după sarcină este
  cantitatea, deci o sarcină numită „Materiale" nu este confundată cu un bloc.

## 2b. Rezolvarea numelor: se caută, nu se creează

**Importul creează doar sarcini și sub-sarcini.** Ele *sunt* structura planului.
Orice resursă — produs, angajat, utilaj, vehicul — trebuie să existe deja:
`_import_creates_products()` întoarce `False` peste tot, iar un nume negăsit
oprește importul cu mesaj. Un record inventat ar fi găsit mai târziu de altcineva
care nu știe de unde a apărut.

Căutarea se face prin `_import_match(model, fields, name, domain, active_test)`,
în două etape:

1. **exact**, cu `=` pe toate câmpurile de identificare — cazul indexat, care nu
   trebuie niciodată reinterpretat;
2. **fără majuscule și fără diacritice** — Postgres nu pliază niciuna:

   | operator | majuscule | diacritice |
   |---|---|---|
   | `=` | ❌ | ❌ |
   | `ilike` | ✅ | ❌ |
   | `ilike` + extensia `unaccent` și `--unaccent` | ✅ | ✅ |

   Ca să nu depindem de o extensie, `like_pattern()` construiește un pattern
   `=ilike` cu `_` (un caracter) în locul literelor pe care se construiesc
   diacriticele românești — `a` (ă â), `i` (î), `s` (ș), `t` (ț) — plus orice
   caracter non-ASCII. Pattern-ul e **intenționat larg**: ce lasă să treacă este
   apoi eliminat comparând `fold()` (lowercase + diacritice pliate). Așa merg
   ambele direcții — fișier fără diacritice pe bază de date cu, și invers.

Două lucruri pe care le garantează etapa a doua:

- **`=ilike`, nu `ilike`.** Pattern-ul trebuie să acopere **tot** textul, deci
  `caramida` găsește `Cărămidă` dar niciodată `Caramida rosie`. Cu `ilike`
  (`%…%`) ar fi prins-o, de-aceea nu e folosit.
- **Ambiguitatea se refuză, nu se rezolvă.** Dacă două înregistrări pliază la
  același text — `Caramida` și `Cărămidă` în catalog, `caramida` în fișier —
  importul se oprește și le numește pe amândouă. A lua prima ar planifica pe cea
  greșită în liniște. O potrivire **exactă** nu ajunge niciodată aici, deci
  scrierea exactă rămâne calea de ieșire.

Ordinea pentru produse (`_import_find_product`): referință internă sau nume →
dicționarul `construction.product.mapper`, fiecare pas cu ambele etape.
`_import_check_archived` spune explicit când numele lipsește doar fiindcă
produsul e arhivat.

Câmpurile de identificare, pe resursă:

| Bloc | Căutat după |
|---|---|
| Produse, Subcontractări | `default_code`, `name`, apoi dicționarul de mapări |
| Angajați | `name`, `barcode`, `pin` (ca `sudo`: `pin` e `hr.group_hr_user`), apoi departamentul după `name` |
| Utilaje | `name`, `serial_no` |
| Transport | `license_plate`, `name` |
| Sarcini | `name`, `reference`, în `(proiect, părinte)` |

## 3. Registrul de blocuri — punctul de extensie

```python
class ConstructionImportMixin(models.AbstractModel):
    _inherit = "construction.site.import.mixin"

    def _import_sections(self):
        sections = super()._import_sections()
        sections["equipment"] = {
            "label": _("Equipment"),          # doar pentru mesaje
            "field": "task_equipment_ids",    # one2many pe project.task
            "item_field": "equipment_id",     # many2one care identifică resursa
            "resolver": "_import_resolve_equipment",
            "qty_field": "planned_hours",
            # hour_cost e calculat din utilaj, deci un cost scris direct
            # ar fi recalculat; prețul din fișier merge unde îl citește
            # compute-ul.
            "cost_override_field": "unit_cost_override",
            "date_field": "planned_date",     # data planificată a liniei
            "flag_field": "equipment_ok",     # bifa care face blocul vizibil
        }
        return sections
```

Chei acceptate într-un spec:

| Cheie | Rol |
|---|---|
| `label` | numele blocului în mesaje de eroare |
| `field` | one2many de pe `project.task` care ține liniile |
| `item_field` | many2one al liniei care identifică resursa |
| `item_fields` | `{model: field}` când blocul acceptă mai multe tipuri de înregistrări (manopera: angajat sau departament) |
| `resolver` | numele metodei care transformă un nume în recordset |
| `qty_field` | câmpul de cantitate / ore / km |
| `cost_field` | câmpul de **cost unitar** pe care îl arată formularul, scris verbatim |
| `cost_override_field` | câmpul în care se scrie prețul din fișier când `cost_field` este **calculat** din resursă și n-ar supraviețui unui recalcul (`unit_cost_override`, vezi §5) |
| `date_field` | câmpul de **dată planificată** (`planned_date`); lipsește la subcontractări, care se datează din sarcină — o dată scrisă pentru ele se numără în `dates_ignored` |
| `flag_field` | boolean-ul de pe `project.task` care face blocul vizibil în formular (`product_ok`, `employee_ok`, …); bifat de `_import_reveal` pentru blocurile care au primit linii |

Extensiile se declară pe **mixin**, nu pe `project.task`: doar așa le primesc și
`project.project` și wizard-ul. Cuvintele care deschid blocul stau în
`KNOWN_SECTIONS` din `outline_reader`, iar `_import_section_aliases` le
filtrează la cele care au handler — de aici mesajul „modulul nu este instalat".

Blocuri livrate:

| Cheie | Modul | Model linie |
|---|---|---|
| `product` | `construction_site_product_import` | `project.task.product` |
| `employee` | `construction_site_employee_plan_import` | `project.task.employee` |
| `equipment` | `construction_site_equipment_plan_import` | `project.task.equipment` |
| `subcontracting` | `construction_site_subcontracting_plan_import` | `project.task.subcontracting` |
| `transport` | `construction_site_transport_plan_import` | `project.task.transport` |

## 4. Algoritmul de scriere

`_import_outline(data, project, task=None)`:

1. `_import_read_outline` → arbore.
2. Blocurile fără sarcină deasupra lor sunt permise numai când se importă **pe o
   sarcină**; pe proiect sunt eroare.
3. `_import_walk` parcurge arborele în adâncime. Fiecare sarcină trece prin
   `_import_task`: căutare pe `(project_id, parent_id, name|reference)` cu
   `=ilike`, creare doar dacă nu se găsește. **Aici stă update-ul după nume** —
   fără ID-uri externe.
4. `_import_collect` **acumulează** în `planned`, cheie
   `(task.id, section_key, record.id)` — pe **id-uri**, nu pe recordset-uri:
   același produs găsit exact pe un rând și după pliere pe următorul trebuie să
   ajungă în aceeași intrare, iar asta nu are voie să depindă de cum se
   hash-uiesc două recordset-uri egale.
   cantitățile se adună, costul este ultimul scris. Adunarea
   este ce face ca un produs listat de două ori pe aceeași sarcină să fie
   planificat o dată, cu totalul — iar pentru că suma **înlocuiește** valoarea
   stocată, un al doilea import al aceluiași fișier dă același total, nu dublul.
   Liniile noi se creează cu `default_task_id` în context, ca să își ia data
   planificată de la sarcină, exact cum face una adăugată manual în formular.
5. `_import_flush` scrie: caută în `task[spec["field"]]` linia cu acea resursă;
   dacă există, `write`; dacă nu, `create`. Se actualizează doar prima linie
   găsită — un plan care ține deja aceeași resursă de două ori a fost împărțit
   intenționat, iar unirea ar pierde împărțirea.
6. `_import_reveal` bifează `flag_field` pentru fiecare (sarcină, bloc) care a
   primit linii. Fără asta importul ar scrie corect în liniile unui bloc
   neactivat, care nu se desenează deloc în formular — singurul rezultat pe
   care planificatorul nu îl poate depana. Bifele se pun, nu se scot niciodată.
7. Contoarele întorc `tasks_created/matched`, `lines_created/updated`,
   `products_created`, `dates_ignored`;
   `_import_notification` le transformă în `display_notification`.

Idempotența nu este un efect secundar, ci proprietatea de proiectare: același
fișier importat de N ori dă același rezultat ca importat o dată.

### O coloană în plus, dintr-un modul separat

Coloanele 0-3 ale unei resurse sunt citite de bază; de la
`outline_reader.FIRST_FREE_COLUMN` (4) încolo, un modul își poate citi coloana
lui. Cititorul nu trebuie atins: `_read_item` păstrează rândul întreg în
`item["cells"]`, împreună cu `item["name_column"]`, iar `item_cell(item, offset)`
întoarce celula verbatim — fără trim, pentru că o coloană care deosebește două
planuri trebuie să păstreze și spațiile.

Restul se face prin patru cârlige pe mixin, niciunul dintre ele nefiind nevoie
să fie rescris integral:

| Cârlig | Ce decide |
|---|---|
| `_import_sections` | în ce câmp al liniei scrie coloana (o cheie în plus în spec) |
| `_import_entry_key` | dacă coloana deosebește două planuri — adaugi valoarea la tuplu |
| `_import_entry` | duce valoarea din fișier până la scriere (o cheie în plus în acumulator) |
| `_import_line_filters` | cum se regăsește în Odoo linia pe care rândul o revizuiește |
| `_import_line_vals` | scrierea propriu-zisă |

Două reguli care trebuie respectate de orice asemenea modul:

1. **`_import_entry_key` și `_import_line_filters` merg împreună.** Dacă pui
   ceva în cheie fără predicatul corespunzător, al doilea rând e separat în
   memorie dar găsește în baza de date linia primului și o rescrie.
2. **Un predicat se aplică doar când fișierul numește valoarea.** O coloană
   goală nu înseamnă „linia fără nimic acolo", ci „fișierul nu spune nimic
   despre coloana asta" — altfel un plan scris înainte ca modulul să existe
   s-ar dubla la primul reimport.

`_import_flush` iterează `planned.values()`, nu cheile, tocmai ca aritatea
cheii să rămână treaba unui singur loc. Secțiunea blocului este purtată în
`entry["section"]`.

Un modul scris așa are în jur de 100 de linii și **nicio copie** din bază.

Identitatea din bază este **resursa + data planificată**: același material la
două date sunt două livrări și primesc câte o linie, iar rândurile care coincid
pe amândouă se adună. Costul și cantitatea nu intră în identitate, deci se
revizuiesc pe loc.

Data participă în amândouă locurile — `_import_entry_key` și
`_import_line_filters` — exact cum trebuie s-o facă orice coloană care
deosebește două planuri. Predicatul se aplică doar când fișierul numește data
(`has_date`), ca un plan scris fără coloana de dată să se regăsească în
continuare.

## 5. Costurile planificate

Costurile din acest cod sunt **cheltuieli**, deci negative, și sunt de regulă
derivate din prețul resursei. Regula coloanei de cost este una singură:

> valoare scrisă → aceea se folosește; celulă goală **sau `0`** → prețul din
> sistem, iar linia îl urmează mai departe dacă se schimbă.

Partea grea e „aceea se folosește". Patru din cele cinci câmpuri de cost unitar
sunt **computed & stored**, derivate din resursă:

| Model | Câmp | Derivat din |
|---|---|---|
| `project.task.product` | `planned_cost_unit` | `product_id.standard_price` |
| `project.task.employee` | `hourly_cost` | angajat / departament / sarcină |
| `project.task.equipment` | `hour_cost` | `equipment_id.cost` |
| `project.task.transport` | `km_cost` | `transport_id.sale_km_price` |
| `project.task.subcontracting` | `planned_cost_unit` | — câmp simplu |

O valoare scrisă direct într-un câmp calculat dispare la primul recalcul. De
aceea cele patru modele au primit un câmp `unit_cost_override`, iar compute-ul
lor îl citește **înaintea** resursei:

```python
@api.depends("equipment_id", "equipment_id.cost", "unit_cost_override")
def _compute_hour_cost(self):
    for s in self:
        if s.unit_cost_override:
            s.hour_cost = s.unit_cost_override
            s.hour_cost_company = s.convert_company(
                s.unit_cost_override, s.currency_id, s.task_id.create_date)
            continue
        ...
```

Astfel prețul din plan supraviețuiește oricărui recalcul, iar o linie care **nu**
impune un preț continuă să urmeze catalogul, exact ca înainte. `0` în fișier
înseamnă „fără preț impus", deci golește `unit_cost_override` și readuce linia pe
prețul din sistem.

La `project.task.product` compute-ul stă deoparte când proiectul are
`task_edit_price` (formularul deține prețul), de aceea specul de produse scrie
**ambele** câmpuri: `planned_cost_unit` pentru cazul cu bifă și
`unit_cost_override` pentru restul. Unul din două aterizează întotdeauna, iar
`material_planned_cost` se calculează din el.

`project.task.subcontracting.planned_cost_unit` a fost lărgit de la `Integer` la
`Float`: un cost unitar de 7,8 lei rotunjit la 8 muta în tăcere fiecare total
planificat.

### Deadline pe sarcină

Celulele din dreapta numelui unei sarcini sunt consumate ca sub-sarcini
înlănțuite, deci nu era loc liber pentru un atribut. Excepția e **o dată**: un
nume de sarcină nu se citește niciodată ca dată, așa că `_push_task` ia celula
următoare ca `date_deadline` dacă `looks_like_date` o recunoaște, și o consumă.

```
Fundatie | 2026-06-30              -> sarcină cu termen
Fundatie | Cofraje                 -> sarcină + sub-sarcină
Fundatie | 2026-06-30 | Cofraje    -> amândouă
```

Termenul se scrie și pe sarcinile **existente**, în `_import_task` — altfel o
revizie de termen n-ar ajunge niciodată la sarcinile deja create.

### Data planificată pe linie

A patra coloană a unei resurse este data ei planificată. `_read_item` o citește
cu `to_date` (text, `datetime` de la openpyxl sau serial de la xlrd — toate trei
ajung `date`), `_import_collect` o duce în acumulator, iar `_import_line_vals` o
scrie în `spec["date_field"]`:

| Bloc | Model linie | Câmp |
|---|---|---|
| `product` | `project.task.product` | `planned_date` |
| `employee` | `project.task.employee` | `planned_date` |
| `equipment` | `project.task.equipment` | `planned_date` |
| `transport` | `project.task.transport` | `planned_date` |
| `subcontracting` | `project.task.subcontracting` | — datat din sarcină |

`project.task.subcontracting` nu are `planned_date`: liniile lui își calculează
`planned_date_start/end` din `task_id.planned_date_begin` și `date_deadline`
(vezi `construction_site_planning_subcontracting`). Specul lui nu are deci
`date_field`, iar o dată scrisă în dreptul lui este jurnalizată și numărată în
`dates_ignored`, nu aruncată în tăcere.

Linia nouă fără dată în fișier o ia mai departe de la sarcină: `create` se face
cu `default_task_id`, iar `default_get`-ul din `project.task.product` o umple din
`planned_date_begin`.
Atât `planned_cost_unit` cât și `project.task.product.material_planned_cost` au
primit `readonly=False` în
`construction_site` (comentariu în `project_task_product.py`): formularul îl
oferea deja pentru editare cu `readonly="not task_edit_price"`, iar
`_compute_material_planned_cost` nu îi atribuie nimic în acel caz — fără
`readonly=False` ORM-ul îl trata totuși ca readonly, atributul din view era
ignorat și `create()`/`write()` nu protejau valoarea. Același raționament era
deja documentat pe `project.task.subcontracting.planned_cost`.

## 6. Compatibilitate cu formatul plat

`import_xls` (pe `project.task` și `project.project`) și `execute` (pe wizard) au
devenit **dispecere**: dacă fișierul este outline merg pe drumul nou, altfel apelează
`_import_flat_xls` / `_execute_flat`, care conțin codul de dinainte, neschimbat.

Modulele care extindeau fluxul plat au fost mutate pe noile nume:

| Înainte | Acum |
|---|---|
| `ProjectTask.import_xls` (employee, equipment) | `ProjectTask._import_flat_xls` |
| `ProjectTaskProductImport.execute` (employee, equipment) | `ProjectTaskProductImport._execute_flat` |

Cine extinde fluxul plat din afara acestui repo trebuie mutat la fel: `import_xls`
nu mai întoarce lista de dicționare când fișierul este outline, ci o acțiune de
notificare.

Ambele fluxuri cheamă `_import_reveal`, deci și importul plat bifează blocul în
care a scris.

`project.site.procurement` nu a fost atins — fluxul de aprovizionare are propriul
`import_xls` și propria logică de potrivire.

## 7. Puncte de extensie, pe scurt

| Metodă | Când o suprascrii |
|---|---|
| `_import_sections` | adaugi un tip de resursă |
| `_import_section_aliases` | adaugi cuvinte care deschid un bloc |
| `_import_creates_products` | decizi dacă un produs necunoscut se creează (wizard-ul întoarce `False`) |
| `_import_find_product` | schimbi ordinea de căutare în catalog |
| `_import_check_archived` | schimbi ce se întâmplă cu un record arhivat |
| `_import_match` | schimbi cum se potrivește un nume |
| `_import_product_vals` | schimbi cum arată produsul creat automat |
| `_import_task_vals` | pui câmpuri suplimentare pe sarcinile create |
| `_import_line_vals` | scrii câmpuri suplimentare pe linii |
| `_import_reveal` | schimbi ce se bifează după scriere |
| `_import_notification` | schimbi mesajul final |

## 7b. Unde stau controalele în formular

Pe **proiect**: după *Metodă de facturare*, ca `label` + `div.o_row`. Nu există
buton de descărcare a unui fișier exemplu — a fost scos, împreună cu modelul
care îl genera.

Pe **sarcină**: în grupul `construction_data` („Construction"), **nu** pe tab-ul
*Produse*. Tab-ul acela are `invisible="… or product_ok == False"`, iar importul
este chiar cel care pune bifa `product_ok` — un control care trăiește acolo nu
poate fi atins pe o sarcină care încă nu are produse. După import tab-ul apare
singur, cu liniile pe el.

Într-un `group`, un `button` lăsat liber ocupă o celulă a grilei și decalează tot
ce urmează; de aceea câmpul și butoanele stau într-un singur rând.

## 8. Limite cunoscute

- Se citește **prima foaie** a workbook-ului.
- Importul nu șterge niciodată linii: ce scoți din fișier rămâne în Odoo.
- Numele resursei **nu** este împărțit după `/` (fișierul plat face asta pentru
  unitatea de măsură). Un produs se poate numi „Beton C25/30", iar unitatea de
  măsură vine din catalog.
- Fișierul nu poartă descriere pe linie: descrierea rămâne cea calculată din
  produs.
- `0` în coloana de cost înseamnă „fără preț impus", nu „cost zero". Un cost
  planificat de zero se obține corectând prețul resursei în sistem.
- O sarcină numită exact ca un cuvânt de bloc are nevoie de prefixul `Sarcina`.
- Un rând de două celule formate numai din etichete de coloană este citit ca
  legendă; o sarcină numită „Cost" cu o sub-sarcină „Data" ar cădea în acest caz
  și are nevoie de prefixul `Sarcina`.
- Cuvintele de bloc și legenda fișierului exemplu **nu** sunt traduse:
  vocabularul fișierului trebuie să rămână același, altfel un template generat în
  altă limbă nu ar mai putea fi citit înapoi.
