# Ghid utilizator — Import plan de șantier din Excel

## 1. Descriere

Modulul încarcă într-un singur fișier Excel tot ce planifici pe un șantier:
**sarcini, sub-sarcini** și, pentru fiecare dintre ele, **produse (materiale),
manoperă (angajați), utilaje, subcontractări și transport**.

Fișierul este o **schemă (outline)**: coloana în care începe un rând arată pe ce
nivel se află. O sarcină se scrie în coloana A, o sub-sarcină cu o coloană mai la
dreapta, iar blocul de resurse al unei sarcini tot cu o coloană mai la dreapta
decât sarcina lui. Nu există ID-uri, coduri externe sau foi separate: doar nume.

Pentru că fișierul conține doar nume, **poate fi reimportat**. La al doilea
import sarcinile și liniile deja existente sunt **actualizate**, nu duplicate —
exact ce trebuie când devizul se revizuiește în Excel și se încarcă din nou.

O linie planificată este recunoscută după **resursă + data planificată**.
Același material livrat la trei date sunt trei livrări, deci trei linii, nu una
cu cantitatea totală. Rândurile care au aceeași resursă și aceeași dată sunt
același plan și li se adună cantitățile.

Fișierul vechi, cu un produs pe rând (Produs | Sarcină | Cantitate), continuă să
funcționeze pe același câmp. Modulul recunoaște singur despre care dintre cele
două formate este vorba.

## 2. Configurare

Nu este nevoie de nicio configurare la instalare. Câmpurile pe care le vezi în
interfață sunt:

| Unde | Câmp / buton | La ce folosește |
|---|---|---|
| Proiect (formular) | **Importă planul din fișier XLS** | Câmpul în care încarci fișierul. Apare doar pe proiectele bifate ca șantier (*Is Construction Site*). |
| Sarcină → grupul **Construction** | aceleași controale | Aici, nu pe tab-ul *Produse*: tab-ul acela este ascuns până când bifa *Produse* este pusă, iar importul este chiar cel care o pune. După import tab-ul apare, cu liniile pe el. |
| Proiect (formular) | **Import** | Pornește importul fișierului încărcat. Apare doar după ce ai atașat un fișier. | Îți dă un fișier `.xlsx` completat ca exemplu, cu o sarcină, o sub-sarcină și câte un bloc pentru fiecare tip de resursă pe care baza ta de date îl poate planifica. Punctul de plecare recomandat. |
| Sarcină (formular) | aceleași trei | La fel, dar planificarea se aplică sarcinii curente: blocurile scrise de la coloana A aparțin sarcinii pe care ești, iar sarcinile numite în fișier devin sub-sarcini ale ei. |
| Proiect → **Editare prețuri** (`task_edit_price`) | bifă | Controlează dacă **costul planificat al materialelor** se poate scrie de mână pe formularul sarcinii. Bifa nu mai influențează importul: coloana *Cost unitar* din fișier este păstrată în ambele cazuri. |

> Modulele care planifică manopera, utilajele, subcontractările și transportul
> sunt separate (`construction_site_employee_plan_import`,
> `construction_site_equipment_plan_import`,
> `construction_site_subcontracting_plan_import`,
> `construction_site_transport_plan_import`). Un bloc pentru care modulul nu este
> instalat nu este ignorat în silență: importul se oprește cu un mesaj care
> spune exact ce lipsește.

## 3. Pași de utilizare

### 3.1 Înțelege structura fișierului

O singură foaie. O **sarcină** este un nume, opțional urmat de o **dată** — care
este termenul ei. O **resursă** are patru coloane și nimic mai mult, numărate de
la numele ei:

| Coloană | Conținut |
|---|---|
| Numele resursei | prima celulă completată a rândului, în interiorul unui bloc |
| +1 | **Cantitate** (bucăți, kg, mc — pentru manoperă și utilaje: **ore**; pentru transport: **km**) |
| +2 | **Cost unitar** planificat (lei/bucată, lei/oră, lei/km). Gol sau `0` = ia prețul din sistem |
| +3 | **Data planificată** a liniei (`2026-03-01` sau `01.03.2026`) |

Restul coloanelor din dreapta nu se citesc **de modulul de bază**. Un modul
instalat separat le poate citi — așa se adaugă o coloană cerută de un singur
client, fără să schimbe importul pentru toți ceilalți. Dacă nu ai instalat un
asemenea modul, ce scrii acolo este pur și simplu ignorat.

**Costul unitar** funcționează la fel pentru toate blocurile:

* scrii o valoare → **aceea** se folosește, indiferent de ce are resursa în
  sistem și indiferent de bifa *Editare prețuri*;
* lași celula **goală sau pe `0`** → linia ia prețul unitar **din sistem**:
  prețul de cost al produsului, costul orar al angajatului sau al meseriei,
  costul pe oră al utilajului, prețul pe km al vehiculului. Și dacă mai târziu
  se schimbă prețul în sistem, linia îl urmează.

Reimportând cu `0` (sau cu celula golită) pe o linie care avea un cost scris din
fișier, linia **revine** la prețul din sistem. Excepție: pe un proiect cu
*Editare prețuri*, un cost scris de mână pe formular nu este șters de un
reimport care nu mai numește niciun preț — acolo formularul rămâne stăpânul
prețului.

**Data planificată** se completează pentru materiale (*Dată livrare planificată*),
manoperă, utilaje și transport. Subcontractările nu au o dată proprie: ele sunt
datate de sarcina pe care sunt planificate, iar dacă scrii totuși o dată în
dreptul lor, importul o ignoră și îți spune câte a ignorat.

O celulă de dată lăsată goală **nu șterge** data existentă: linia păstrează data
pe care o are deja, iar o linie nouă o ia de la sarcină, exact ca una adăugată
manual în formular. Deci poți reimporta un fișier fără coloana de dată fără să
pierzi datele planificate.

Dacă planifici o dată dar nu și un cost, poți lăsa celula de cost goală și scrie
data imediat după cantitate — un cost nu arată niciodată ca o dată, așa că
importul o recunoaște la locul ei.

Cuvintele care deschid un bloc de resurse — se scriu în celula din stânga primei
resurse:

| Cuvânt în fișier | Ce planifică |
|---|---|
| `Produse`, `Materiale` | materiale pe sarcină (`Produse` din sarcină) |
| `Angajati`, `Manopera` | ore de manoperă, pe angajat sau pe departament (meserie) |
| `Utilaje`, `Echipamente` | ore de utilaj |
| `Subcontractari` | lucrări subcontractate |
| `Transport` | kilometri pe vehicul |

Orice altă valoare aflată la începutul unui rând este **numele unei sarcini**.
Dacă ai de făcut o sarcină care se numește chiar „Produse", scrie în celula din
stânga ei cuvântul `Sarcina` (sau `Task`).

### 3.2 Exemplu comentat

```
      A          B            C              D       E        F
1     Sarcina    Denumire     Cantitate      Cost    Data                 <- legendă, ignorată
2     Fundatie                                                            <- sarcină (coloana A)
3                Produse      Beton C25/30   120     310   2026-03-01     <- bloc + prima resursă
4                             Fier beton     4500    5.2   2026-03-04     <- încă o resursă
5                Angajati     Zidar          80      26    2026-03-05     <- meserie (departament)
6                Utilaje      Macara turn    24      180                  <- fără dată: o ia de la sarcină
7                Cofraje                                                  <- SUB-sarcină a lui Fundatie
8                             Produse        Panel   40    95             <- blocul sub-sarcinii
9     Structura                                                           <- altă sarcină, nivel A
```

Termenul unei sarcini se scrie chiar lângă numele ei; o dată nu poate fi
confundată cu un nume de sub-sarcină:

```
Fundatie     2026-06-30                  <- sarcină cu termen
Fundatie     Cofraje                     <- sarcină + sub-sarcină
Fundatie     2026-06-30    Cofraje       <- amândouă
```

Termenul se scrie și pe o sarcină care există deja, deci o revizie de termen se
propagă la reimport.

Reguli de care merită să ții minte doar trei:

1. **Coloana în care începi = nivelul.** Coloana A = sarcină principală, o
   coloană mai la dreapta = sub-sarcină a celei de deasupra.
2. **Blocul stă cu o coloană la dreapta sarcinii lui**, iar resursele lui cu
   încă una.
3. Un bloc scris din nou la nivelul unei sub-sarcini **revine la sarcina părinte**
   (rândul 7–8 mai sus arată invers: sub-sarcina închide blocul de deasupra).

Poți scrie și compact, tot pe un rând: `Fundatie | Produse | Beton C25/30 | 120 | 310`.

### 3.3 Încarcă și importă

1. Completează fișierul (păstrează sau șterge rândul de legendă — ambele merg).
2. Salvează ca `.xlsx` (sau `.xls`).
3. Deschide proiectul (sau sarcina) → câmpul **Importă planul din fișier XLS** →
   alege fișierul.
4. Apasă **Import**.
5. Citește notificarea: câte sarcini au fost create și câte existau deja, câte
   linii planificate au fost create și câte actualizate, și — dacă e cazul —
   câte date planificate au fost ignorate.

### 3.4 Ce vezi după import

Pe formularul sarcinii, fiecare tip de resursă este ascuns până când bifa lui
este pusă (**Produse**, **Angajați**, **Utilaje**, **Subcontractări**,
**Transport**). Importul **bifează singur** blocurile în care a scris linii, ca
să vezi imediat ce a intrat.

Se bifează doar blocurile care au primit linii, și doar pe sarcinile care le-au
primit: o sarcină pe care fișierul doar o numește, fără resurse, rămâne cum era.
Bifele nu se scot niciodată la import — fișierul spune ce s-a planificat, nu ce
trebuie ascuns.

### 3.5 Revizuiește planul și reimportă

Modifică în același fișier cantitățile sau costurile, adaugă sarcini sau resurse
noi, apoi importă din nou **același fișier**. Ce exista este actualizat; ce e nou
se adaugă.

> **Important:** importul nu șterge niciodată. O linie pe care o scoți din
> fișier rămâne în Odoo — ștergerea rămâne o decizie manuală, ca să nu poți
> pierde din greșeală o planificare pe care altcineva a completat-o în Odoo.

> **De ținut minte când revizuiești:** data planificată **identifică** linia.
> Dacă schimbi în fișier data unui rând deja importat, importul nu mută linia
> veche — planifică una **nouă**, iar cea veche rămâne pe loc, cu cantitatea ei.
> Importul nu poate deosebi „am mutat livrarea" de „am mai adăugat o livrare",
> iar varianta care nu pierde date este a doua. Dacă voiai o mutare, corectează
> linia veche pe formular, sau șterge-o și reimportă.
>
> O celulă de dată **goală** nu identifică nimic: fișierul nu spune nimic despre
> date, deci se regăsește linia existentă și i se lasă data neatinsă.
>
> Cantitatea și costul se revizuiesc liniștit: ele nu intră în identitatea
> liniei.

### 3.6 Ce se întâmplă cu numele care nu se potrivesc

Un nume se caută în patru feluri, în ordine, și fiecare potrivire este un
record care **nu** se mai creează a doua oară:

1. referința internă (`default_code`) sau numele, exact;
2. dicționarul de mapări învățate din importurile anterioare;
3. numele, fără diferență între literă mare și mică (`Fier beton` = `FIER BETON`);
4. dacă produsul există dar este **arhivat**, importul se oprește și spune asta —
   nu creează al doilea, ca să nu ai două articole identice, unul invizibil.

Aceeași căutare este folosită și de fișierul plat, nu doar de cel outline.

**Importul creează doar sarcini și sub-sarcini.** Orice resursă trebuie să existe
deja; un nume negăsit oprește importul cu eroare pe rândul respectiv.

| Resursă | Căutată după |
|---|---|
| Produs, Subcontractare | referință internă, nume, apoi dicționarul de mapări |
| Angajat / meserie | nume, cod de bare sau **PIN** al persoanei; altfel numele departamentului |
| Utilaj | nume sau număr de serie, în Mentenanță |
| Vehicul | număr de înmatriculare sau nume, în Parc Auto |

Toate se caută **fără să conteze majusculele și diacriticele**: `BETON C25/30
ARMATURA` găsește `Beton C25/30 armătură`, și invers. La fel pentru sarcini —
`Fundatie radier` găsește `Fundație radier`.

Potrivirea este pe **tot** numele, nu pe o bucată din el: `caramida` găsește
`Cărămidă`, dar **nu** `Caramida rosie`. Iar dacă în catalog există două
denumiri care diferă doar prin majuscule sau diacritice (`Caramida` și
`Cărămidă`), importul se oprește și ți le arată pe amândouă în loc să ghicească
— scrie atunci referința internă sau numele exact.

## 4. Depanare

| Mesaj | De ce apare | Ce faci |
|---|---|---|
| *Te rugăm să alegi un fișier pentru import!* | Ai apăsat **Import** fără să atașezi fișierul. | Atașează fișierul în câmp, apoi apasă Import. |
| *Nimic de importat: fișierul nu conține nicio sarcină și niciun bloc de resurse.* | Foaia este goală sau conține doar rândul de legendă. | Verifică dacă ai completat **prima foaie** a fișierului — se citește doar ea. |
| *Rândul N: fișierul începe cu un bloc 'Produse' înainte de a numi o sarcină.* | Ai importat **pe proiect** un fișier care începe direct cu resurse. | Pe proiect, primul rând completat trebuie să fie o sarcină în coloana A. Un fișier care începe cu resurse se importă **pe o sarcină**. |
| *Rândul N: blocul 'X' nu are nicio sarcină deasupra lui.* | Blocul este scris mai la stânga decât orice sarcină. | Mută blocul cu o coloană la dreapta față de sarcina lui. |
| *Rândul N, coloana B: această bază de date nu poate importa un bloc 'Utilaje' — modulul care îl planifică nu este instalat.* | Fișierul planifică o resursă pentru care modulul lipsește. | Instalează modulul corespunzător, sau scoate blocul din fișier. |
| *Rândul N, coloana D (Quantity): 'zece' nu este un număr.* | În coloana de cantitate există text. | Cantitățile și costurile se scriu ca numere. Virgula zecimală este acceptată (`12,5`). |
| *Rândul N, coloana A: sarcina trebuie să aibă un nume.* | Ai marcat un rând cu `Sarcina` dar nu ai scris numele. | Scrie numele sarcinii în celula din dreapta cuvântului `Sarcina`. |
| *Rândul N: produsul 'X' nu există în catalog.* | Importul nu creează niciodată produse. | Adaugă produsul în catalog, sau scrie referința lui internă. |
| *Rândul N: 'X' nu este nici angajat, nici departament.* | Numele din blocul `Angajati` nu se potrivește. | Scrie numele exact al persoanei, sau numele departamentului pentru o meserie. |
| *Rândul N: 'X' nu este înregistrat ca utilaj.* | Utilajul nu există în Mentenanță. | Adaugă utilajul, cu costul pe oră, apoi reimportă. |
| *Rândul N: 'X' nu este un vehicul din parcul auto.* | Vehiculul nu există în Parc Auto. | Scrie numărul de înmatriculare sau adaugă vehiculul. |
| *Tip de fișier invalid, sunt permise doar fișiere .xls sau .xlsx* | Ai încărcat `.csv`, `.ods` sau altceva. | Deschide fișierul în Excel și salvează-l ca `.xlsx`. |
| *Date planificate ignorate: N.* (în notificare, nu eroare) | Ai scris o dată în dreptul unei **subcontractări**. Liniile de subcontractare nu au dată proprie: se datează din sarcină. | Nimic de reparat. Dacă vrei alte date, mută lucrarea pe o sub-sarcină cu termenul potrivit. |
| *Rândul N: '...' este în catalog dar arhivat.* | Produsul există, dar arhivat. | Dezarhivează-l, sau scrie numele produsului activ pe care îl voiai. Importul refuză să creeze un al doilea articol identic. |
| *The product X should not have a project nor a project template since it will not generate project.* | Eroare Odoo la crearea unui produs: produsul a preluat proiectul din contextul formularului de pe care ai apăsat Import. | Reparat: produsele se creează cu context curățat și `project_id` explicit gol. Dacă apare din nou, e un produs deja existent în catalog cu proiect pe el — corectează-l pe fișa produsului. |
| Costul planificat nu este cel din fișier | Ai lăsat celula goală sau ai scris `0` — amândouă înseamnă „ia prețul din sistem". | Scrie costul în fișier dacă vrei să-l impui. Ca să planifici efectiv un cost zero, corectează prețul resursei în sistem. |
| Butonul **Import** nu apare pe sarcină | Sarcina are deja aprovizionări lansate. | Planul se importă înainte de aprovizionare; modifică liniile manual sau lucrează pe altă sarcină. |
| Importul spune că a scris linii, dar nu le vezi pe sarcină | Bifa blocului a fost scoasă manual după import. | Pune din nou bifa blocului (Produse / Angajați / Utilaje / Subcontractări / Transport) pe sarcină. |
