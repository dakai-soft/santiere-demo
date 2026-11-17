# Ghid de proces — Import subcontractări din fișierul de plan

## 1. Descriere

Modulul-punte face ca lucrările subcontractate să intre în Odoo **prin același
fișier** ca restul planului de șantier. Fără el, devizul ar trebui împărțit:
materialele prin import, subcontractările introduse manual.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|---|---|---|
| Ofertant / deviz | Scrie blocul `Subcontractari` în fișierul de plan, cu cantități și costuri unitare | Excel |
| Manager de proiect | Importă fișierul, verifică liniile de subcontractare pe sarcini | Proiect / Sarcină |
| Achiziții | Transformă liniile planificate în comenzi către subantreprenori | Achiziții |
| Responsabil date de bază | Curăță produsele-serviciu create automat de import (denumiri, categorie, furnizori) | Catalog produse |

## 3. Fazele procesului (ciclul de viață)

1. **Completare** — blocul `Subcontractari` se scrie sub sarcina lui, cu o
   coloană mai la dreapta.
2. **Import** — pe același buton ca restul planului.
3. **Rezolvare denumire** — se caută în catalog (referință internă, nume,
   dicționar de mapări); dacă nu se găsește, se creează un produs de tip
   serviciu.
4. **Scriere** — linia din `project.task.subcontracting` se creează sau, dacă
   produsul este deja planificat pe sarcină, se actualizează.
5. **Revizie** — se reîncarcă același fișier după fiecare revizie de deviz.

```
   Excel: bloc Subcontractari
              │
              v
   Import plan (proiect / sarcină)
              │
              v
   Produs în catalog? ──nu──> creare produs serviciu
              │ da                    │
              v                       v
   Linie existentă pe sarcină? ──nu──> creare linie
              │ da
              v
   Actualizare cantitate și cost unitar
              │
              v
   Achiziție către subantreprenor
```

## 4. Când se aplică

- La intrarea unei lucrări noi cu poziții subcontractate.
- La fiecare revizie a devizului de subcontractare.
- **Nu** după lansarea aprovizionării pe sarcină.

## 5. Controale și guvernanță

| Control | Cum funcționează |
|---|---|
| Instalare automată | `auto_install`: blocul apare exact când baza de date poate planifica subcontractări. |
| Bloc lipsă raportat | Fără modul, un fișier cu bloc `Subcontractari` este refuzat cu mesaj clar, nu ignorat. |
| Produse create ca servicii | Nu se creează consumabile de stoc pentru lucrări subcontractate. |
| Costul total | Se scrie doar pe proiectele cu *Editare prețuri*; altfel se calculează din costul unitar. |
| Fără ștergeri | O poziție scoasă din fișier rămâne în plan. |

## 6. Ciclu recomandat

| Moment | Activitate |
|---|---|
| La deschiderea lucrării | Verifică ce poziții din deviz sunt subcontractate și adaugă-le în fișier |
| După primul import | Curăță produsele-serviciu create automat: categorie, furnizor, unitate de măsură |
| După fiecare revizie | Reimportă același fișier; verifică în notificare câte linii au fost actualizate |
| Înainte de achiziție | Confirmă cantitățile și costurile unitare pe sarcină, apoi lansează comenzile |
