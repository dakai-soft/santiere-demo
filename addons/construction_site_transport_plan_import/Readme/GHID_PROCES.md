# Ghid de proces — Import transport din fișierul de plan

## 1. Descriere

Modulul-punte face ca transportul să intre în Odoo **prin același fișier** ca
restul planului de șantier. Fără el, kilometrii planificați ar trebui introduși
manual, separat de materialele din același deviz.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|---|---|---|
| Ofertant / deviz | Scrie blocul `Transport` în fișierul de plan: vehicul, kilometri, cost pe kilometru | Excel |
| Manager de proiect | Importă fișierul, verifică liniile de transport pe sarcini | Proiect / Sarcină |
| Responsabil parc auto | Ține vehiculele în Parc auto, cu numere de înmatriculare și costuri actualizate | Parc auto |
| Dispecer / logistică | Folosește planul pentru programarea curselor | Transport / Planificare |

## 3. Fazele procesului (ciclul de viață)

1. **Pregătire** — vehiculele există în Parc auto, cu numărul de înmatriculare.
2. **Completare** — blocul `Transport` se scrie sub sarcina lui, cu o coloană mai
   la dreapta; cantitatea este în kilometri.
3. **Import** — pe același buton ca restul planului.
4. **Rezolvare vehicul** — căutare după număr de înmatriculare, apoi după nume.
   Fără potrivire → eroare, importul se anulează în întregime.
5. **Scriere** — linia din `project.task.transport` se creează sau, dacă
   vehiculul este deja planificat pe sarcină, se actualizează.
6. **Revizie** — se reîncarcă același fișier după fiecare revizie de deviz.

```
   Parc auto: vehicule cu număr de înmatriculare
              │
              v
   Excel: bloc Transport (km, cost/km)
              │
              v
   Import plan (proiect / sarcină)
              │
              v
   Vehicul găsit? ──nu──> eroare pe rândul N, import anulat
              │ da
              v
   Linie existentă pe sarcină? ──nu──> creare linie
              │ da
              v
   Actualizare kilometri și cost pe km
              │
              v
   Programare curse / urmărire cost
```

## 4. Când se aplică

- La intrarea unei lucrări noi cu transport planificat.
- La fiecare revizie a devizului de transport.
- **Nu** după lansarea aprovizionării pe sarcină.

## 5. Controale și guvernanță

| Control | Cum funcționează |
|---|---|
| Instalare automată | `auto_install`: blocul apare exact când baza de date poate planifica transport. |
| Vehicule doar existente | Importul nu creează vehicule: un vehicul inventat ar planifica un cost pe kilometru de zero. |
| Potrivire după număr | Numărul de înmatriculare este căutat primul, fiind identificatorul unic. |
| Bloc lipsă raportat | Fără modul, un fișier cu bloc `Transport` este refuzat cu mesaj clar, nu ignorat. |
| Fără import parțial | Un vehicul negăsit anulează întregul import. |
| Fără ștergeri | O poziție scoasă din fișier rămâne în plan. |

## 6. Ciclu recomandat

| Moment | Activitate |
|---|---|
| Înainte de primul import | Verifică în Parc auto numerele de înmatriculare și costurile pe kilometru |
| La deschiderea lucrării | Completează blocul `Transport` pe sarcinile care au transport în deviz |
| După fiecare revizie | Reimportă același fișier; verifică în notificare câte linii au fost actualizate |
| Lunar | Compară kilometrii planificați cu cei realizați, în rapoartele de cost |
