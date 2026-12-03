# Ghid utilizator — Șantier din comanda de vânzare

## 1. Descriere

Când confirmați o comandă de vânzare pentru lucrări de construcții, Odoo creează automat
proiectul și sarcinile (mecanismul standard *Vânzări → Proiect*). Modulul transformă acest
proiect într-un **șantier**:

- proiectul primește numele lucrării (**Obiectiv**), cerut la confirmare dacă lipsește;
- proiectul este marcat ca șantier și primește depozitul comenzii;
- managerul de proiect este persoana aleasă la confirmare;
- materialele de pe comandă nu pleacă în livrare: devin resurse planificate pe sarcinile
  șantierului;
- fiecare sarcină creată dintr-o linie de serviciu are valoarea liniei (*Subtotal sarcină*) și
  numele după descrierea liniei.

Fluxul complet ofertă → șantier → decont este descris în
[docs/business/module/20-construction_site_sale_project.md](../../docs/business/module/20-construction_site_sale_project.md).

## 2. Configurare

Modulul se instalează singur când există aplicațiile *Șantier* (`construction_site`) și
*Vânzări → Proiect* (`sale_project`).

| Setare / câmp | Unde | Ce face și de ce există |
|---------------|------|-------------------------|
| **Crează proiect de construcții** | Fișa produsului, sub *Creează la comandă* | Marchează serviciul care deschide un șantier. Apare doar pentru *Creează la comandă* = *Proiect și sarcină* sau *Proiect*. O comandă cu un astfel de produs nu se confirmă fără **Obiectiv**. |
| **Obiectiv** | Comandă de vânzare (completat prin fereastra de confirmare) | Numele șantierului: devine numele proiectului și al contului analitic. Comanda cu obiectiv este o comandă de construcție (materialele ei nu se livrează). |
| **Manager proiect** | Fereastra *Set Construction Project Name* | Persoana care creează proiectul și devine managerul lui. Obligatoriu. |
| **Nume obiectiv principal** | Fereastra *Set Construction Project Name*; *Setări → Șantier* | Numele sarcinii de organizare a șantierului (implicit *Organizare de șantier*). Setarea este a companiei: schimbarea din fereastră se păstrează pentru următoarele șantiere. |
| Limba clientului | Fișa clientului → *Limbă* | Odoo scrie descrierea liniilor comenzii în limba clientului; numele sarcinilor se ia din această descriere. |

## 3. Pași de utilizare

### 3.1. Oferta

1. *Vânzări → Comenzi → Nou*; alegeți clientul.
2. Adăugați serviciul de construcții (produsul cu **Crează proiect de construcții**).
3. Pentru fiecare parte a lucrării, adăugați o **secțiune** (de exemplu *Fundație*) urmată de
   liniile ei: servicii și materiale.
4. Pe liniile de serviciu, sub numele produsului, scrieți descrierea lucrării. Exemplu:

   ```
   Produs general
   Tencuieli interioare
   ```

### 3.2. Confirmarea

1. Apăsați **Confirmă**.
2. Dacă comanda nu are obiectiv, se deschide fereastra *Set Construction Project Name*:
   - **Denumire Proiect Șantier**: numele lucrării, de exemplu *Bloc A — Str. Lalelelor 3*;
   - **Manager proiect**: managerul șantierului;
   - **Nume obiectiv principal**: numele sarcinii de organizare (opțional de modificat).
3. Apăsați **Execută**. Comanda se confirmă și se creează:
   - proiectul *Bloc A — Str. Lalelelor 3*, marcat ca șantier, cu depozitul comenzii și managerul
     ales;
   - contul analitic cu același nume;
   - sarcinile din liniile de serviciu și sarcinile secțiunilor, cu materialele planificate.

### 3.3. Numele sarcinilor create din linii de serviciu

Numele sarcinii se ia din descrierea liniei, după regula Odoo:

| Descrierea liniei | Numele sarcinii | Descrierea sarcinii |
|-------------------|-----------------|---------------------|
| `Produs general` + **o** linie (`Tencuieli interioare`) | `Tencuieli interioare` | goală |
| `Produs general` + mai multe linii (`Tencuieli`, `Zugrăveli`) | `Produs general` | `Tencuieli`, `Zugrăveli` |
| doar `Produs general` | `Produs general` | goală |
| un text care nu începe cu numele produsului, pe o linie | textul | goală |

Denumirea produsului se compară **în limba clientului**, limba în care Odoo a scris descrierea.
Rezultatul nu depinde de limba utilizatorului care confirmă: un utilizator cu interfața în engleză
care confirmă comanda unui client român obține sarcina *Tencuieli interioare*, nu *General
Product*. *Subtotal sarcină* este subtotalul liniei (fără TVA).

### 3.4. Materialele

Liniile cu produse stocabile ale unei comenzi de construcție nu creează livrare. Fiecare devine
resursă planificată (cantitatea comandată) pe sarcina cu numele secțiunii de deasupra ei, creată
dacă nu există; materialele fără secțiune merg pe sarcina *Products Task*. *Subtotal sarcină* al
acestor sarcini adună valoarea materialelor.

### 3.5. Duplicarea comenzii

O comandă duplicată nu păstrează proiectul (nici contractul, când `smart_contract_project` e instalat) originalului: la confirmare se creează un
șantier nou.

## 4. Depanare

| Situație / mesaj | De ce apare | Ce faceți |
|------------------|-------------|-----------|
| La **Confirmă** se deschide *Set Construction Project Name* | Comanda are un serviciu care creează șantier și nu are obiectiv. | Completați numele și managerul, apoi **Execută**. |
| Câmpul **Manager proiect** este marcat roșu, **Execută** nu merge | Managerul de proiect este obligatoriu. | Alegeți un utilizator intern. |
| La confirmarea mai multor comenzi deodată, fereastra nu are câmp de nume și se redeschide | Fereastra cere numele doar pentru o singură comandă. | Confirmați comenzile de construcții una câte una. |
| Materialele comenzii nu au livrare | Comportament voit: la o comandă cu obiectiv, materialele se aprovizionează prin șantier. | Folosiți documentul de aprovizionare al șantierului. |
| Sarcina poartă numele produsului (*General Product*) în loc de descriere | Versiunile anterioare 19.0.0.0.3 comparau denumirea produsului în limba utilizatorului; când aceasta diferea de limba clientului, descrierea nu era recunoscută. | Actualizați modulul; redenumiți manual sarcinile create înainte. |
| Sarcina poartă numele produsului deși descrierea are text sub el | Descrierea are mai multe linii sub numele produsului: Odoo păstrează numele produsului și mută liniile în descrierea sarcinii. | Scrieți descrierea pe o singură linie sau redenumiți sarcina. |
