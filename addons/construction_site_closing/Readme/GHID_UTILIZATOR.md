# Ghid utilizator — Închidere șantier

## Pentru administratorii de șantier și contabili

## 1. Descriere

La finalul lucrărilor un șantier se închide ca o perioadă contabilă: se verifică tot ce trebuie
să fie în ordine, se rezolvă sau se acceptă diferențele, se validează, iar la final șantierul
(depozitul, proiectul, sarcinile) nu mai apare în listele de lucru.

Pentru fiecare șantier există un document **Închidere șantier**, cu trei stări:

| Stare | Ce înseamnă | Ce puteți face |
|-------|-------------|----------------|
| **Nou** | Închiderea e în lucru; verificările se recalculează din date | Rezolvați problemele (consum, retur, facturi), marcați verificări, reîmprospătați, validați |
| **Verificat** | Toate verificările sunt în regulă sau acceptate; rezultatele sunt înghețate | Închideți șantierul sau resetați la *Nou* |
| **Închis** | Depozitul, proiectul și sarcinile sunt arhivate | Consultați; redeschideți dacă e nevoie |

Fiecare **verificare** are un rezultat:

- 🟢 **Verificat** — datele sunt în regulă sau un utilizator a acceptat situația;
- 🔴 **Anomalie** — ceva trebuie rezolvat (stoc rămas, facturi lipsă etc.);
- 🔵 **De verificat** — sistemul nu poate decide singur; un om trebuie să verifice și să marcheze.

Nimic nu se șterge: comenzile, facturile, transferurile și notele contabile rămân în sistem.

## 2. Configurare

Modulul nu are setări; după instalare apar butonul din proiect și meniul *Închideri șantier*.

| Element | Unde | Ce face și de ce există |
|---------|------|-------------------------|
| Butonul **Închide șantierul** | Fișa proiectului de tip șantier, în antet | Deschide documentul de închidere al șantierului (îl creează la prima apăsare). După închidere, butonul se numește **Închidere șantier** și deschide documentul pentru consultare sau redeschidere. Doar pentru grupul *Construction Site Administrator*. |
| Meniul **Închideri șantier** | *Șantier → Închideri șantier* | Lista tuturor închiderilor (implicit cele în curs; scoateți filtrul pentru a le vedea și pe cele închise), cu numărul de probleme și starea. |
| **Garanție (luni)** (*Warranty (months)*) | Documentul de închidere, doar la tipul *Cu garanție* | Durata garanției după recepție, implicit **24** de luni (completați-o din contract). Se poate modifica și după închidere, până la închiderea definitivă; modificarea e notată în chatter. |
| **Sfârșit garanție** (*Warranty End Date*) | Documentul de închidere (după închidere) și lista *Închideri șantier* | Calculat: data închiderii + lunile de garanție. Doar pentru închiderile *Cu garanție*. Arată când se poate face închiderea definitivă; folosit și de dashboard-uri și de intervențiile Field Service. |
| **Arhivează contul analitic** | Documentul de închidere | Bifat implicit. La închidere arhivează contul analitic al proiectului, dar numai dacă niciun alt proiect activ nu îl folosește. Contul arhivat nu mai poate fi ales pe documente noi; rapoartele vechi rămân. |

**Ce trebuie să existe deja** (din modulul *Construction Site*): depozitul șantierului (butonul
*Generate Warehouse*), ruta de retur spre depozitul de aprovizionare (creată odată cu depozitul),
locația și tipul de consum pe proiect.

## 3. Pași de utilizare

### 3.1. Deschiderea închiderii

```
Șantier → Proiect de construcții → <șantierul> → Închide șantierul
```

Se deschide documentul **Închidere <șantier>**, în starea *Nou*, cu lista verificărilor. Sus apar
două contoare: **Probleme** (verificări roșii sau albastre) și **În regulă**.

### 3.2. Verificările

| Secțiune | Verificare | Anomalie când | Butonul 🔍 deschide |
|----------|------------|---------------|----------------------|
| Stoc șantier | **Fără stoc rămas pe șantier** | Depozitul șantierului (fără locația de consum) mai are produse | Stocul rămas |
| Stoc șantier | **Fără operațiuni în curs** | Există transferuri spre sau dinspre șantier nevalidate | Transferurile |
| Stoc șantier | **Materiale recepționate consumate sau returnate** | Sarcini cu materiale recepționate, nici consumate, nici returnate | Sarcinile |
| Contabilitate stoc | **Fără valoare de stoc rămasă pe șantier** | Valoarea de inventar a stocului rămas nu e zero | Stocul rămas |
| Contabilitate stoc | **Consumuri înregistrate în contabilitate** | Consumuri cu evaluare perpetuă fără notă contabilă postată. La **evaluare periodică** rezultatul e *De verificat*: mesajul arată valoarea consumată, pe care contabilul o verifică la închiderea de inventar | Consumurile |
| Facturare | **Comenzi de vânzare facturate** | Comenzile de vânzare confirmate ale șantierului au sume nefacturate (facturile ciornă nu contează ca facturate). Mesajul: comandat / facturat / rămas | Comenzile |
| Facturare | **Decont facturat** | Doar pe șantierele facturate prin decont: valoarea sarcinilor e mai mare decât cea facturată | Sarcinile |
| Facturare | **Fără facturi client ciornă** | Facturi client nepostate pe contul analitic al proiectului sau din comenzile șantierului | Facturile |
| Facturare | **Achiziții recepționate** | Linii de achiziție cu bunuri (sau servicii facturate pe cantitatea recepționată) nerecepționate integral | Liniile de achiziție |
| Facturare | **Achiziții facturate** | Linii de achiziție cu cantitate rămasă de facturat | Liniile de achiziție |
| Facturare | **Fără facturi furnizor ciornă** | Facturi furnizor nepostate pe contul analitic al proiectului sau din liniile de achiziție ale șantierului | Facturile |

Comenzile de vânzare ale șantierului sunt cele legate de proiect (comanda proiectului, liniile
de vânzare ale sarcinilor) și cele cu linii pe contul analitic al proiectului. Liniile de
achiziție ale șantierului sunt cele cu proiectul pe ele, cele create din materialele sarcinilor
și cele cu contul analitic al proiectului. Sumele în altă monedă sunt convertite în moneda
companiei la cursul zilei.

Butonul **Reîmprospătează** recalculează verificările (se recalculează și după fiecare acțiune
pe stoc și la fiecare deschidere din proiect).

### 3.3. Eliberarea stocului

Butoanele de deasupra listei (doar în starea *Nou*):

1. **Consumă materialele rămase** — pentru fiecare sarcină cu materiale recepționate și
   neconsumate se creează un transfer de consum pe diferența *recepționat − consumat*.
2. **Transferă materialele rămase** — se creează transferuri spre depozitul de aprovizionare
   pentru stocul rămas (o singură dată pe produs și locație).
3. Transferurile trebuie **validate** de magazioner: pe verificarea *Fără operațiuni în curs*
   apăsați 🔍, deschideți transferul și apăsați **Validează**. Cât timp există operațiuni în
   curs, consumul și transferul sunt blocate (altfel cantitățile s-ar dubla).
4. **Arhivează depozitul** (opțional acum; altfel se face la închidere) — arhivează depozitul,
   locațiile, tipurile de operațiuni, rutele și regulile lui. Merge doar fără stoc și fără
   operațiuni în curs.

> **Consum sau transfer?** Consumul trece materialele pe costul lucrării; transferul le întoarce
> în depozitul central, pentru alt șantier. Le puteți combina.

### 3.4. Marcarea manuală a unei verificări

Când o anomalie e acceptată (de exemplu, o sumă rămasă de facturat care nu se mai facturează)
sau o verificare *De verificat* a fost controlată:

1. Apăsați **Marchează verificat** pe rândul verificării.
2. Rezultatul devine *Verificat*, numele dumneavoastră apare în coloana **Verificat de**, iar în
   chatter rămâne nota *<verificare>: Anomalie → Verificat*.
3. Reîmprospătarea nu mai schimbă acest rezultat (mesajul, cu cifrele, se actualizează în
   continuare). Butonul ↻ (**Înapoi la rezultatul automat**) anulează marcarea.

### 3.5. Validarea

Apăsați **Validează**. Verificările se recalculează; dacă vreuna e *Anomalie* sau *De verificat*,
apare lista lor și documentul rămâne *Nou*. Altfel, starea devine **Verificat**: rezultatele se
îngheață, se rețin data și utilizatorul. **Resetează** întoarce documentul la *Nou*.

### 3.6. Tipul închiderii

Pe document, câmpul **Tipul închiderii** (butoane radio) se alege în starea *Nou* sau *Verificat*:

| Tip | Ce face la *Închide șantierul* | Când îl alegeți |
|-----|--------------------------------|-----------------|
| **Cu garanție** | Proiectul trece în etapa **Garanție**. Proiectul și depozitul rămân active, pentru intervențiile din garanție. | Lucrare recepționată, cu perioadă de garanție. |
| **Definitivă** (implicit) | Arhivează depozitul, proiectul cu sarcinile și, opțional, contul analitic. | Lucrare încheiată, fără garanție sau după garanție. |

Modulele de personalizare pot adăuga alte tipuri (de exemplu *Cu O&M*).

La tipul *Cu garanție* apare câmpul **Garanție (luni)** (implicit 24). După închidere,
documentul arată **Sfârșit garanție** = data închiderii + lunile de garanție. Dacă durata se
corectează ulterior (de exemplu, 36 de luni), data de sfârșit se recalculează. După *Închide
definitiv* durata nu se mai poate modifica.

### 3.7. Închiderea

În starea *Verificat* apăsați **Închide șantierul** și confirmați. La închiderea **definitivă** se
arhivează:

- depozitul (dacă nu era deja arhivat), cu locațiile, tipurile de operațiuni, rutele, regulile
  și rutele de reaprovizionare spre el;
- proiectul și **toate sarcinile** lui;
- contul analitic, dacă e bifat *Arhivează contul analitic* și nu îl folosește alt proiect activ.

La celelalte tipuri, proiectul și depozitul rămân active; banda documentului arată **Închis,
șantier păstrat**.

Rezumatul tuturor verificărilor (rezultat și mesaj) și tipul închiderii se notează în
chatter-ul închiderii și al proiectului. Starea devine **Închis**.

### 3.8. Închiderea definitivă, la final de garanție

Când se ajunge la **Sfârșit garanție** (lista *Închideri șantier* are coloana cu această dată),
pe o închidere *Închisă* cu șantierul păstrat, **Închide definitiv** arhivează depozitul,
proiectul și contul analitic, ca la închiderea definitivă. Depozitul trebuie să fie gol (stocul
din intervențiile de garanție consumat sau returnat). Verificările nu se recalculează.

### 3.9. Vânzările pe un șantier închis sau în garanție

Pe un șantier **în garanție** (etapa *Garanție*, inclusiv mutat manual în această etapă),
**închis** (închiderea în starea *Închis*, orice tip) sau **arhivat** nu se mai adaugă vânzări:

- șantierul nu mai apare în câmpul **Proiect** al comenzii de vânzare;
- o comandă nu se poate salva legată de șantier: prin **Proiect**, prin **distribuția analitică**
  a unei linii (contul analitic al șantierului) sau printr-un **produs care creează sarcini în
  șantier**;
- o ciornă făcută înainte de închidere nu se mai poate **confirma**.

Comenzile confirmate dinainte rămân și se facturează în continuare, inclusiv avansurile, dar nu
li se pot adăuga linii noi.

**Refacturarea cheltuielilor** se oprește și ea. O factură de furnizor (sau o cheltuială) cu un
produs refacturabil, pe contul analitic al șantierului, se postează normal și costul rămâne pe
șantier, dar nu se mai adaugă linie pe comanda de vânzare. Pe factură apare o notă:
*„… nu s-a refacturat pe S0…: șantierul … este închis sau în garanție.”*

O factură refacturată cât șantierul era deschis își păstrează refacturarea: dacă e resetată în
ciornă și postată din nou (sau i se corectează distribuția analitică), se leagă la loc de linia
ei de pe comandă. Dacă între timp i s-a mărit cantitatea, i s-a schimbat unitatea de măsură
într-una mai mare sau produsul, nu se mai refacturează (apare nota), pentru că diferența ar fi o
vânzare nouă. O factură anulată sau resetată în ciornă cât șantierul era deschis își pierde
refacturarea: postată după închidere, nu se mai refacturează. O comandă copiată care conține
linii de refacturare pe un șantier blocat nu se poate confirma.
Facturile de furnizor ale unui șantier deschis se refacturează normal, chiar dacă comanda lui
are și linii pe un șantier în garanție.

Un cont analitic folosit și de un alt proiect deschis nu blochează: linia poate fi a acelui
proiect. **Redeschide** (3.10) deblochează vânzările.

### 3.10. Redeschiderea

Pe o închidere *Închisă*, **Redeschide** aduce șantierul cum era înainte de închidere: reactivează
proiectul (cu sarcinile), depozitul și contul analitic arhivat de închidere, refac etapa
proiectului, și întoarce documentul la *Nou*. Odoo reactivează toate sarcinile proiectului,
inclusiv cele arhivate înainte de închidere.

## 4. Depanare

| Mesaj / situație | De ce apare | Ce faceți |
|------------------|-------------|-----------|
| Cheltuiala de pe factura de furnizor nu apare pe comanda de vânzare; pe factură: *„… nu s-a refacturat pe …”* | Șantierul e închis, arhivat sau în etapa *Garanție*: costul se înregistrează pe șantier, dar nu se refacturează clientului. | Pe un șantier în garanție nu există vânzări. Dacă cheltuiala trebuie refacturată, se redeschide închiderea și se postează din nou factura (după *Resetează în ciornă*). |
| *Nu se pot adăuga vânzări pe șantierul …: este închis sau în garanție.* | Comanda e legată de un șantier închis, arhivat sau în etapa *Garanție* (proiect, cont analitic pe o linie sau produs cu sarcini în șantier), la salvare sau la confirmare. | Pe un șantier în garanție nu există vânzări. Dacă vânzarea e reală, se face pe alt proiect sau se redeschide închiderea. |
| *Șantierul este deja închis definitiv.* | **Închide definitiv** pe o închidere deja arhivată. | Nimic de făcut. |
| *Unele verificări nu sunt trecute; rezolvați-le sau marcați-le verificate: …* | La validare, verificările din listă sunt *Anomalie* sau *De verificat*. | Rezolvați-le sau, dacă situația e acceptată, **Marchează verificat**. |
| *Șantierul are operațiuni în curs: …* | Consum sau transfer cerut cât timp există transferuri nevalidate; mesajul le listează (primele 10). | **Afișează operațiunile în curs** deschide transferurile: validați-le sau anulați-le. |
| *Nu mai există materiale recepționate de consumat.* | Toate materialele recepționate pe sarcini sunt consumate sau returnate. | Nimic de consumat; continuați. |
| *Nu există materiale rămase de returnat.* | Depozitul nu mai are stoc din produsele de pe sarcini. | Produsele rămase care nu sunt pe nicio sarcină se mută cu un transfer intern obișnuit. |
| *Depozitul șantierului are încă stoc sau operațiuni în curs. …* | Arhivarea depozitului (sau închiderea) cu stoc rămas, chiar dacă verificarea a fost marcată manual. | Eliberați stocul și validați transferurile. |
| *Această acțiune nu este disponibilă în starea curentă a închiderii.* | Acțiunea nu corespunde stării (de exemplu, consum pe o închidere *Verificat*). | **Resetează** la *Nou*, apoi reluați. |
| *Verificările se pot modifica doar cât timp închiderea nu este validată.* | Marcare pe o închidere *Verificat* sau *Închis*. | **Resetează** / **Redeschide**. |
| *No route for internal transfer* | Lipsește ruta de retur spre depozitul de aprovizionare. | Administratorul verifică ruta *<depozit>: Retur la <depozit aprovizionare>* (*Inventar → Configurare → Rute*). |
| *No route Consume* | Lipsește ruta de consum a depozitului. | Administratorul verifică ruta *<depozit>: Consume* și locația de consum a proiectului. |
| *You can't disable locations … because they still contain products.* | O locație a depozitului mai are stoc (de exemplu, în custodie). | Mutați sau regularizați stocul din locația indicată. |
| *… have default source or destination locations within warehouse …* | Un tip de operațiune din alt depozit folosește implicit o locație a șantierului. | Administratorul schimbă locațiile implicite ale acelui tip de operațiune. |
| *Comenzi de vânzare facturate* rămâne roșu după facturare | Factura e încă ciornă. | Postați factura și reîmprospătați. |
| *Consumuri înregistrate în contabilitate* e albastru | Evaluare periodică: consumurile nu au note contabile. | Contabilul verifică valoarea la închiderea de inventar și marchează verificarea. |
| Butonul **Închide șantierul** nu apare | Proiectul nu e șantier sau nu aveți grupul *Construction Site Administrator*. | Verificați proiectul sau cereți dreptul. |
