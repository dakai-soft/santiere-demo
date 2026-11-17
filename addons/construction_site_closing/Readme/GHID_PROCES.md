# Ghid proces — Închidere șantier

## Pentru management, șefi de șantier și contabilitate

## 1. Descriere

Șantierul se închide după recepția lucrărilor, la fel ca o perioadă contabilă în Odoo: un
document de închidere adună **verificări** calculate din date (stoc, contabilitate, facturare),
fiecare verificare se rezolvă sau se acceptă de un responsabil, documentul se **validează**, apoi
șantierul se **închide** (depozit, proiect, sarcini și cont analitic arhivate). Nimic nu se
șterge, iar închiderea se poate redeschide.

## 2. Cine, ce face

| Rol | Responsabilitate | Unde |
|-----|------------------|------|
| Administrator șantier (*Construction Site Administrator*) | Deschide închiderea, decide consumul sau returul, validează, închide, redeschide | *Proiect → Închide șantierul*; *Șantier → Închideri șantier* |
| Șef de șantier / magazioner | Inventarul fizic final; validează transferurile de consum și de retur | Transferurile deschise din verificarea *Fără operațiuni în curs* |
| Responsabil depozit central | Recepționează materialele returnate | *Inventar → Operațiuni* |
| Contabil | Verifică valoarea stocului și consumurile; marchează *Consumuri înregistrate în contabilitate* la evaluarea periodică; postează facturile ciornă | Documentul de închidere, secțiunea *Contabilitate stoc*; *Contabilitate* |
| Responsabil contract / vânzări | Emite factura finală sau decontul; acceptă (marchează) sumele care nu se mai facturează | *Vânzări → Comenzi*; decontul proiectului |
| Achizitor | Închide comenzile de achiziție: recepție, factură sau anularea cantităților care nu mai vin | *Achiziții → Comenzi* |

## 3. Fazele procesului (ciclul de viață)

1. **Deschidere** — administratorul apasă *Închide șantierul* în proiect; documentul se creează
   în starea *Nou* și verificările se calculează.
2. **Eliberarea stocului** — inventar fizic, consum pe sarcini sau retur în depozitul central,
   validarea transferurilor.
3. **Rezolvarea verificărilor** — fiecare anomalie se rezolvă la sursă (factură, recepție,
   postare) sau se acceptă cu *Marchează verificat* (aprobatorul rămâne pe verificare, schimbarea
   în chatter). Verificările *De verificat* cer întotdeauna o decizie umană.
4. **Validare** — *Validează* reușește doar fără verificări roșii sau albastre; documentul trece
   în *Verificat*, rezultatele se îngheață.
5. **Închidere** — se alege tipul (*Cu garanție* / *Definitivă*, plus tipurile adăugate de
   personalizări), apoi *Închide șantierul*:
   * *Definitivă*: arhivarea depozitului (dacă nu s-a făcut la faza 2), a proiectului cu
     sarcinile și, opțional, a contului analitic; starea *Închis*;
   * *Cu garanție*: proiectul trece în etapa *Garanție*, proiectul și depozitul rămân active;
     starea *Închis* (șantier păstrat). Se completează *Garanție (luni)* (implicit 24); *Sfârșit
     garanție* = data închiderii + lunile de garanție.
6. **Închidere definitivă** (la *Sfârșit garanție*) — *Închide definitiv* arhivează depozitul, proiectul și
   contul analitic. Durata garanției nu se mai poate modifica.
7. **(Opțional) Resetare / redeschidere** — *Resetează* (din *Verificat*) sau *Redeschide* (din
   *Închis*) întorc documentul la *Nou*.

```mermaid
flowchart TD
    A[Proiect: Închide șantierul] --> B[Închidere: Nou<br/>verificări calculate]
    B --> C{Anomalii / De verificat?}
    C -->|stoc rămas| D[Consumă / Transferă<br/>validare transferuri]
    C -->|facturi, recepții| E[Rezolvare la sursă]
    C -->|acceptat| F[Marchează verificat<br/>aprobator + chatter]
    D --> B
    E --> B
    F --> B
    C -->|nu| G[Validează → Verificat<br/>rezultate înghețate]
    G -->|Resetează| B
    G --> T{Tipul închiderii}
    T -->|Definitivă| H[Închide șantierul → Închis<br/>depozit, proiect, sarcini, cont analitic arhivate]
    T -->|Cu garanție| W[Închide șantierul → Închis<br/>proiect în etapa Garanție, șantier activ]
    W -->|final de garanție: Închide definitiv| H
    H -->|Redeschide| B
    W -->|Redeschide| B
```

## 4. Când se aplică

| Situație | Se aplică? |
|----------|------------|
| Lucrări terminate și recepționate | Da, integral |
| Șantier suspendat pe termen lung | Parțial: eliberarea stocului și arhivarea depozitului din documentul de închidere; nu se validează |
| Șantier anulat înainte de începere | Da; de obicei rămân doar verificările de facturare |
| Perioadă de garanție cu intervenții | Validarea și închiderea se amână până la finalul garanției |
| Proiect care nu e șantier | Nu: butonul nu apare |

## 5. Controale și guvernanță

| Control | Cum e implementat |
|---------|-------------------|
| Acces | Documentul, meniul și butonul doar pentru *Construction Site Administrator*; regulă multi-companie pe document |
| O singură închidere pe șantier | Constrângere unică pe proiect |
| Verificări obiective | Calculate din date la deschidere, la fiecare acțiune pe stoc, la *Reîmprospătează* și la *Validează* |
| Acceptarea unei diferențe | Explicită, pe verificare (*Marchează verificat*), cu aprobatorul reținut și notă în chatter; reversibilă cât timp documentul e *Nou* |
| Validare | Blocată cât timp există verificări *Anomalie* sau *De verificat* |
| Înghețare | În *Verificat* și *Închis* verificările nu se mai recalculează și nu se mai pot marca |
| Fără dublarea consumurilor/retururilor | Blocate cât timp există operațiuni în curs |
| Depozitul nu se arhivează cu stoc | Verificare reală (nu cea marcată manual) înainte de arhivare, plus regulile Odoo |
| Urmă de audit | Chatter: crearea, marcările manuale, schimbările de stare cu dată și utilizator, arhivarea depozitului, rezumatul închiderii, redeschiderea |
| Reversibilitate | *Resetează*, *Redeschide*; nimic nu se șterge |

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| Cu 1–2 săptămâni înainte de final | Deschideți închiderea; urmăriți verificările de facturare (recepții și facturi furnizor lipsă) |
| La recepția lucrărilor | Inventar fizic; consum și retur; validarea transferurilor; arhivarea depozitului |
| După factura finală / decont | Postarea facturilor ciornă; verificarea *Comenzi de vânzare facturate* / *Decont facturat* |
| La închiderea de inventar a lunii | Contabilul verifică valoarea consumată și marchează verificarea contabilă |
| După rezolvarea tuturor verificărilor | *Validează*, apoi *Închide șantierul* |
| La recepție, închidere *Cu garanție* | Completarea *Garanție (luni)* din contract |
| Lunar, în perioada de garanție | Urmărirea *Sfârșit garanție* (lista închiderilor, dashboard-ul *Șantiere în garanție*) |
| La final de garanție (dacă e cazul) | Închiderea amânată; *Închide definitiv* |
