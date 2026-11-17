# Ghid de proces — Import plan de șantier din Excel

## 1. Descriere

Devizul unui șantier se face în Excel, nu în Odoo: ofertantul primește
antemăsurătoarea, o completează cu cantități și prețuri și abia apoi lucrarea
intră în sistem. Modulul închide acest decalaj: un **singur fișier**, cu o
singură foaie, aduce în Odoo întreaga structură a lucrării — sarcini,
sub-sarcini și, pentru fiecare, materialele, manopera, utilajele,
subcontractările și transportul planificate.

Pentru că fișierul nu conține ID-uri, ci doar nume, el rămâne **sursa de adevăr
editabilă**: la fiecare revizie a devizului se reîncarcă același fișier și
planul din Odoo se actualizează, în loc să se dubleze.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|---|---|---|
| Ofertant / deviz | Completează fișierul outline pornind de la exemplul descărcat: sarcini, sub-sarcini, cantități, costuri unitare | Excel |
| Manager de proiect | Bifează proiectul ca șantier, decide dacă prețurile se planifică pe sarcină (*Editare prețuri*), încarcă fișierul și pornește importul | Proiect → formular |
| Șef de șantier | Importă sau revizuiește planul unei singure sarcini și al sub-sarcinilor ei | Sarcină → formular |
| Responsabil date de bază | Ține catalogul de produse, utilajele în Mentenanță, vehiculele în Parc Auto și departamentele/angajații în HR, ca numele din fișier să se potrivească | Odoo (module de bază) |
| Achiziții | Preia liniile planificate în aprovizionare și comenzi | Aprovizionare / Achiziții |

## 3. Fazele procesului (ciclul de viață)

1. **Pregătire** — datele de bază există: produse în catalog, angajați și
   departamente în HR, utilaje în Mentenanță, vehicule în Parc auto. Importul nu
   le creează.
2. **Completare** — devizul se scrie în schemă: sarcina în coloana A, blocul de
   resurse cu o coloană la dreapta, resursele cu încă una.
3. **Încărcare** — fișierul se atașează în câmpul *Importă planul din fișier XLS*,
   pe proiect sau pe o sarcină.
4. **Recunoaștere format** — modulul citește foaia și decide singur dacă este
   schema nouă sau fișierul plat vechi (un produs pe rând).
5. **Rezolvare nume** — fiecare nume devine o înregistrare: sarcină (după nume
   sau referință internă), produs (referință, nume, dicționar de mapări),
   angajat sau departament, utilaj, vehicul.
6. **Scriere** — sarcinile lipsă se creează, liniile planificate se creează sau
   se **actualizează** dacă resursa este deja planificată pe sarcină.
7. **Confirmare** — o notificare spune câte sarcini și câte linii au fost create
   și actualizate, câte produse au intrat în catalog și câte costuri au fost
   ignorate.
8. **Revizie** — devizul se modifică în Excel și se importă din nou; se reia de
   la pasul 3.

```
   ┌──────────────────────┐
   │ Descarcă exemplul    │
   └──────────┬───────────┘
              v
   ┌──────────────────────┐        revizia devizului
   │ Completează în Excel │<───────────────────────────┐
   └──────────┬───────────┘                            │
              v                                        │
   ┌──────────────────────┐                            │
   │ Încarcă în câmp      │                            │
   └──────────┬───────────┘                            │
              v                                        │
   ┌──────────────────────┐   plat    ┌─────────────────────────┐
   │ Recunoaștere format  ├──────────>│ Import produse (vechi)  │
   └──────────┬───────────┘           └─────────────────────────┘
              │ outline                                │
              v                                        │
   ┌──────────────────────┐   nume negăsit  ┌──────────────────┐
   │ Rezolvare nume       ├────────────────>│ Eroare pe rândul │
   └──────────┬───────────┘                 │ N, import anulat │
              v                             └──────────────────┘
   ┌──────────────────────────────────┐
   │ Sarcini: creare sau regăsire     │
   │ Linii: creare sau ACTUALIZARE    │
   └──────────┬───────────────────────┘
              v
   ┌──────────────────────┐
   │ Notificare rezultat  ├────────────────────────────┘
   └──────────────────────┘
```

Importul rulează într-o singură tranzacție: dacă un rând nu poate fi rezolvat,
**nimic** nu se scrie. Nu există import parțial.

## 4. Când se aplică

- La **intrarea unei lucrări noi** în sistem, imediat după câștigarea ofertei.
- La **revizia devizului** (cantități schimbate, poziții adăugate) — se
  reîncarcă același fișier.
- La **detalierea unei sarcini** existente în sub-sarcini, direct de pe sarcină.
- **Nu** se aplică după lansarea aprovizionării pe sarcină: butonul dispare, ca
  planul să nu se schimbe sub comenzile deja emise.

## 5. Controale și guvernanță

| Control | Cum funcționează |
|---|---|
| Vizibilitate | Câmpul și butoanele apar doar pe proiecte/sarcini marcate ca șantier (*Is Construction Site*). |
| Blocare după aprovizionare | Pe sarcină, importul dispare când sarcina are aprovizionări (`procurement_count > 0`). |
| Drepturi | Importul rulează cu drepturile utilizatorului: are nevoie de scriere pe `project.task` și pe liniile planificate. Crearea de produse cere drept de creare pe `product.product`. |
| Multi-company | Sarcinile se caută întotdeauna **în proiectul curent**; regulile de companie existente pe produse și pe dicționarul de mapări rămân în vigoare. |
| Costul unitar | Valoarea din fișier se impune întotdeauna. Celulă goală sau `0` = linia ia prețul din sistem (prețul de cost al produsului, costul orar, costul pe oră, prețul pe km) și îl urmează mai departe. Bifa *Editare prețuri* nu influențează importul, doar editarea manuală pe formular. |
| Fără ștergeri | Importul creează și actualizează, niciodată nu șterge. O linie scoasă din fișier rămâne în Odoo. |
| Doar sarcini se creează | Nicio resursă nu se creează din fișier: un nume negăsit oprește importul. Catalogul și registrele de resurse rămân sub controlul responsabilului de date de bază. |
| Fără import parțial | O singură tranzacție: orice eroare anulează tot. |
| Trasabilitate | Mapările confirmate manual în aprovizionare (`construction.product.mapper`) sunt folosite și de acest import, deci potrivirile învățate nu se pierd. |

## 6. Ciclu recomandat

| Moment | Activitate |
|---|---|
| La deschiderea lucrării | Bifează proiectul ca șantier; decide *Editare prețuri* (doar pentru editarea manuală); pregătește fișierul de plan |
| Ziua 1 | Completează structura de sarcini și sub-sarcini, fără resurse; importă și verifică arborele |
| Ziua 2 | Completează blocurile de resurse (produse, manoperă, utilaje, subcontractări, transport); importă din nou același fișier |
| După fiecare revizie de deviz | Modifică fișierul, reimportă, citește notificarea (create vs. actualizate) |
| Înainte de aprovizionare | Verifică pe sarcină liniile planificate; de aici înainte planul se modifică manual |
| Lunar / la închiderea etapei | Compară planificatul cu realizatul din rapoartele de cost; corecțiile mari se fac tot prin fișier, cât timp aprovizionarea nu a pornit |
