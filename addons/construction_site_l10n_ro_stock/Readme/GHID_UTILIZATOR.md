# Ghid utilizator — Construction Site l10n RO Stock

## Pentru gestionari, șefi de șantier și contabili

## 1. Descriere

Modulul face legătura dintre șantier (proiectul de construcții cu depozitul lui) și
gestiunea de stoc românească:

- la generarea depozitului de șantier se creează automat **locația de consum** a
  șantierului și ruta de consum;
- **bonul de consum**, darea în folosință și celelalte ieșiri de stoc se validează cu
  dreptul obișnuit **Inventar/Utilizator**; nu e nevoie de *Inventar/Administrator*.

Contabilitatea (conturile, notele contabile) vine din localizarea română
(`l10n_ro_stock_account`); generarea depozitului și consumul pe sarcini vin din
`construction_site`.

## 2. Configurare

Modulul nu are setări proprii.

| Ce | Unde | De ce |
|---|---|---|
| Categoria proiectului, cu secvență și depozit de aprovizionare | proiect → *Categorie* | obligatorii pentru *Generează Depozit Șantier* (`construction_site`) |
| *Locație de consum* / *Tip consum* pe proiect | — | nu se mai completează: proiectul le ia din depozit, după generare |
| Drept *Inventar/Utilizator* | *Setări → Utilizatori* | ajunge pentru recepții, bonuri de consum, transferuri, retururi, dare în folosință |
| Drept *Inventar/Administrator* | *Setări → Utilizatori* | doar pentru ajustarea manuală a valorii și pentru costurile de achiziție (landed costs) |

## 3. Pași de utilizare

### 3.1 Generarea depozitului de șantier

```
Proiect → (proiect de șantier) → Generează Depozit Șantier
```

Butonul îl are *Construction Site Administrator*. Pe lângă depozit, se creează:

- locația **`<Depozit> - Consume`** (tip *Producție*), locația de consum a șantierului;
- ruta **`<Depozit>: Consume`**: din stocul șantierului în locația de consum, cu
  operația de consum a depozitului.

### 3.2 Bonul de consum

```
Inventar → Prezentare generală → <Depozit>: Consum → Nou
```

Gestionarul (cu *Inventar/Utilizator*) completează produsele și cantitățile și
apasă *Validează*. La produsele FIFO, dacă se consumă din mai multe recepții la
prețuri diferite, Odoo împarte linia pe fiecare preț (de ex. 5 buc. la 10 lei și
3 buc. la 20 lei = 110 lei).

### 3.3 Darea în folosință

```
Inventar → Prezentare generală → <Depozit>: Utilizare → Nou
```

Operația *Utilizare* (dare în folosință) se validează la fel. Pe lângă nota de stoc, se înregistrează automat nota în afara
bilanțului (8035).

### 3.3a Uz intern (obiecte de inventar, scule)

Pe linia de aprovizionare din task, coloana **Usage** are două valori: *Work* (implicit,
materiale pentru lucrare) și *Internal Use*, pentru ce folosesc oamenii firmei pe șantier.
Restul se face singur:

| Pas | Ce se întâmplă |
|---|---|
| Aprovizionarea | liniile *Internal Use* merg pe o **comandă de achiziție separată**, marcată *Internal Use* |
| Recepția | operația *Internal Use Receipts* aduce marfa în locația **`<Depozit>/Internal Use`**, nu în stocul lucrării; nu se consumă și nu intră în custodia clientului |
| Factura | linia produsului merge pe **303**, oricare ar fi categoria produsului |
| Darea în folosință | operația *Utilizare* pornește din locația *Internal Use*: **603 = 303** și **8035 = 899** |

### 3.4 Alte ieșiri

Livrarea, returul la furnizor, transferul între depozite și consumul automat de la
recepția în custodie (`naiad_stock_custody`) se validează tot cu
*Inventar/Utilizator*.

## 4. Depanare

| Mesaj / situație | De ce apare | Ce faceți |
|---|---|---|
| *Consume Location (l10n_ro) not configured on warehouse '…'* | depozitul nu are locație de consum (a fost creat înainte de modul sau manual) | regenerați depozitul sau completați *Consume Location (RO)* pe depozit |
| *Consume Picking Type (l10n_ro) not found on warehouse '…'* | depozitul nu are operația de consum RO | verificați că `l10n_ro_stock` e instalat și compania e română |
| *You are not allowed to create 'Product Value' (product.value) records.* la modificarea valorii unei mișcări | ajustarea manuală a valorii e rezervată *Inventar/Administrator* (Odoo standard) | cereți ajustarea unui administrator de stoc |
| Aceeași eroare sau *… 'Journal Entry' (account.move)* la **validarea** unui bon de consum / dare în folosință | modulul e la o versiune mai veche de 19.0.0.0.3 | actualizați modulul |
| Eroare de acces la validarea unui cost de achiziție (landed cost) | costurile de achiziție cer *Inventar/Administrator* (Odoo standard) | validarea o face un administrator de stoc |
| Linia *Internal Use* dă *… has no internal use stock* | aprovizionarea e spre alt depozit decât cel al șantierului, sau depozitul nu are încă stocul de uz intern | alegeți depozitul șantierului; după actualizarea modulului depozitele existente îl primesc automat |
| *Internal use goods are bought: choose the buy route.* | linia *Internal Use* e pe o aprovizionare prin transfer | folosiți cumpărarea; transferul rămâne pentru *Work* |
| *Only a Construction Site Administrator can generate the warehouse.* | butonul cere rolul de administrator de șantier (`construction_site`) | cereți rolul sau generarea de către administrator |
