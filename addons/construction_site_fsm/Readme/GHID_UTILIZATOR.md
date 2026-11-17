# Ghid utilizator — Șantierul în Field Service

## 1. Descriere

După recepție, clădirea predată are nevoie de intervenții: remedieri în garanție sau lucrări noi
cerute de beneficiar. Modulul nu adaugă un proces nou, ci folosește ce are Odoo:

- la **închiderea cu garanție**, proiectul șantierului devine proiect **Field Service** și trece în
  etapa **Warranty** (din modulul de închidere);
- intervențiile sunt **task-uri ale șantierului** — le vedeți în proiect și în aplicația
  *Field Service*, împreună cu toate celelalte intervenții ale firmei;
- intervenția în garanție se marchează cu bifa nativă **Under Warranty**: timpul și materialele
  nu se facturează clientului.

## 2. Configurare

Nu e nimic de configurat.

| Element | Unde | Ce face |
|---------|------|---------|
| **Field Service** (pe proiect) | *Proiect → Setări* | Bifat automat la închiderea cu garanție; se poate bifa și manual. |
| **Field Service enabled** | *Închidere șantier* (vizibil după închidere) | Arată că închiderea a trecut șantierul pe Field Service; la redeschidere se anulează. |
| **Under Warranty** | *Task (intervenție)* | Nativ Odoo: bifat = nu se facturează timpul și materialele. |

## 3. Pași de utilizare

### 3.1. Recepția cu garanție
1. Pe șantier: **Site Closing**, tip **With Warranty**, durata garanției (implicit 24 de luni).
2. Validați verificările și închideți. Proiectul trece în etapa *Warranty* și devine Field Service;
   în istoric apare mesajul *„The site is now a Field Service project”*.

### 3.2. Înregistrarea unei intervenții
1. Din aplicația *Field Service* (sau din proiectul șantierului): **New**, alegeți proiectul
   șantierului.
2. Planificați data și tehnicianul, ca la orice intervenție Field Service.
3. Dacă e defect în garanție, bifați **Under Warranty**; altfel intervenția se facturează normal.
4. Pontați orele pe task; costul intră automat în costurile șantierului.

### 3.3. Sfârșitul garanției
Din închiderea șantierului: **Close Definitively** — proiectul se arhivează.

### 3.4. Redeschiderea
**Reopen** pe închidere readuce șantierul în execuție și scoate bifa *Field Service* (dacă a pus-o
închiderea).

## 4. Depanare

| Ce vedeți | De ce | Ce faceți |
|-----------|-------|-----------|
| Șantierul nu apare în Field Service | Închiderea e definitivă sau nu e încă închisă. | Folosiți închiderea cu garanție sau bifați manual *Field Service* pe proiect. |
| Intervenția s-a facturat deși era în garanție | Bifa *Under Warranty* nu era pusă. | Bifați-o înainte de facturare. |
| „The site is already closed definitively.” | Închiderea definitivă s-a făcut deja. | Nimic de făcut; pentru reluare folosiți *Reopen*. |
