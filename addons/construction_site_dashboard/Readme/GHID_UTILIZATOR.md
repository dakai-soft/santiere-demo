# Ghid utilizator — Dashboard-uri șantiere

## 1. Descriere

În aplicația **Dashboards**, bara din stânga are o singură secțiune, **Construction Site**, cu
câte un meniu pentru fiecare dashboard. Fiecare dashboard răspunde la o singură întrebare și are
filtre în bara de sus.

| Meniu | La ce răspunde |
|-------|----------------|
| Portofoliu șantiere | Care șantiere au probleme și de ce (semafor de risc). |
| Fișă șantier | Tot ce contează pentru un singur șantier. |
| Profitabilitate pe produse și categorii | Ce categorii de lucrări și ce produse din contract aduc bani și care pierd (drill-down categorie → produs). |
| Costuri pe categorii | Manoperă, utilaje, transport, subcontractare, materiale: planificat vs realizat. |
| Cash flow șantiere | Facturat și încasat față de costuri, lună de lună (curba S). |
| Facturare progresivă | Deviz → executat → facturat; situațiile de lucrări. *(cu modulul de devize)* |
| P&L companie | Profitul firmei pe trimestre, comparat cu anul anterior. |
| Aprovizionare materiale | Ce e de comandat, de recepționat și ce a întârziat. |
| Manoperă / Utilaje / Transport | Ore (km) și cost planificat față de efectiv, pe resursă și șantier. *(cu modulele de resurse)* |
| Planificare resurse | Încărcarea planificată pe săptămâni și șantiere. *(cu modulul de planificare)* |
| Șantiere în garanție | Ce garanții expiră, cât costă garanția, ce rețineri sunt de recuperat. *(cu modulul de închidere șantier)* |
| Intervenții după recepție | Task-urile Field Service ale șantierelor recepționate: ore, cost în garanție (*Under Warranty*), facturat. *(cu modulul Field Service)* |
| Șantiere închise | Marja finală a șantierelor terminate, față de cea planificată. |

Toate sumele sunt în **moneda companiei**. Click pe un grafic sau pe un titlu de secțiune
deschide lista din Odoo cu datele respective. Aceleași date se găsesc ca rapoarte (listă, pivot)
în **Construction Site → Reports**: *Portofoliu șantiere, Cash flow șantiere, Aprovizionare
materiale, Profitabilitate pe produs*.

Fiecare șantier are o **Stare șantier**: *În execuție*, *În garanție* sau *Închis*. Starea apare
în toate rapoartele și ca filtru în toate dashboard-urile. Șantierele închise sau arhivate
**rămân** în rapoarte, ca istoric; le vedeți schimbând filtrul *Stare șantier*.

## 2. Configurare

Modulul nu cere configurare. Dashboard-urile apar după instalare, în funcție de drepturi:

| Cine | Vede |
|------|------|
| *Construction Site Employee* | Aprovizionare materiale |
| *Construction Site Executor* (șef de echipă) | tot, mai puțin Profitabilitate pe produs, P&L și Șantiere închise |
| *Construction Site Administrator* | toate dashboard-urile |

| Element | Ce face |
|---------|---------|
| Filtrul **Șantier** | Restrânge tot dashboard-ul la un șantier. Pe *Fișă șantier* e filtrul principal. |
| Filtrele **Manager proiect, Client, Etapă** | Restrâng la șantierele unui manager, client sau etape. |
| Filtrul **Stare șantier** | Prezent în toate dashboard-urile. Alege șantierele *În execuție*, *În garanție* sau *Închise*. Fiecare dashboard pornește cu o valoare implicită (vezi 3.9); o puteți schimba oricând. |
| Filtrul **Perioadă** | Pe Cash flow și P&L alege anul (implicit anul curent); pe Profitabilitate pe produs filtrează după data contractului; pe Costuri și Planificare după dată. |
| Filtrele **Categorie produs / Produs / Categorie material / Departament** | Specifice dashboard-ului. |
| P&L | Utilizatorul are nevoie și de drept de citire în contabilitate. |

**Starea șantierului.** Fără modulul de închidere: șantierul activ e *În execuție*, cel arhivat
*Închis*. Cu modulul *Închidere șantier* (prin *construction_site_dashboard_closing*): închiderea
*Cu garanție* sau etapa *Garanție* dau *În garanție*; închiderea definitivă dă *Închis*.

**Încasat.** Se numără doar plățile **reconciliate pe factură**. În Odoo 19, o plată fără notă
contabilă proprie lasă factura *În plată* până la reconcilierea cu extrasul bancar; până atunci
suma nu apare la *Încasat*.

## 3. Pași de utilizare

### 3.1. Săptămânal: Portofoliu șantiere
1. Cardurile arată valoarea contractelor (cu progresul), costul realizat (față de bugetul pentru
   progresul atins) și marja estimată la final (față de plan).
2. **Unde sunt problemele**: câte șantiere sunt pe roșu / chihlimbar / verde și marja estimată pe șantier.
3. **Șantiere — clasificate după risc**: cele cu probleme sunt primele; coloana *Motiv* spune de ce.

Riscul se calculează **doar pentru șantierele în execuție**; la cele în garanție sau închise
nivelul și motivul sunt goale.

| Nivel | Când |
|-------|------|
| **Risc** | costul depășește cu peste 10% bugetul pentru progres, sau costul estimat la final trece de valoarea contractului. |
| **Atenție** | costul e peste bugetul pentru progres (până la 10%), marja estimată e cu peste 5 puncte sub plan, executatul nefacturat trece de 10% din contract sau neîncasatul de 30% din facturat. |
| **În grafic** | niciuna dintre situațiile de mai sus. |

### 3.2. Pe un șantier: Fișă șantier
1. Alegeți șantierul din filtrul **Șantier**.
2. **De la contract la încasare**: contract, realizat, facturat, încasat, în aceeași scară.
3. **Buget pe categorii**: unde s-a consumat bugetul.
4. **Produsele din contract**: progres, cost și marjă pe fiecare lucrare.

### 3.3. Costuri pe categorii
Planificat vs realizat pe categorii, costul realizat pe lună (din contabilitate) și tabelul
șantier × categorie.

### 3.4. Cash flow șantiere
1. Alegeți anul din **Perioadă**.
2. **Curba S**: cost planificat, cost realizat, facturat și încasat, cumulat de la începutul anului.
   Când încasatul e sub costul realizat, șantierele se finanțează din banii firmei.
3. Încasările și costurile pe lună; facturatul neîncasat pe șantier.

### 3.5. Facturare progresivă
Contractat, executat și executat nefacturat; tabelul pe șantier; situațiile de lucrări pe stare
și ultimele situații.

### 3.6. Aprovizionare materiale
Valoarea planificată, de comandat și de recepționat; valoarea pe stare
(*Necomandat, Comandat parțial, De recepționat, Recepționat*) și lista **materialelor întârziate**
(data de necesar a trecut, nerecepționate integral). Valorile folosesc costul unitar planificat.

### 3.7. Manoperă, Utilaje, Transport
Ore (km) efective față de planificate, gradul de utilizare, costul efectiv față de cel planificat,
top 10 resurse și detaliul pe resursă (diferența pozitivă = depășire).

### 3.8. Profitabilitate pe produse și categorii, P&L companie
- Produsul este cel din linia de contract (comanda de vânzare) a task-ului principal; categoria
  este categoria produsului.
- Sus: valoarea contractului, marja realizată și marja estimată la final.
- *Profitabilitate pe categorii de produse*: tabel cu contract, realizat, cost, marjă și marjă %
  pe fiecare categorie (marja negativă în roșu) și graficul marjelor pe categorii.
- *Produsele cu cea mai mare marjă*: marja realizată și cea estimată, pe produs.
- *Drill-down: categorie → produs*: fiecare categorie cu produsele ei; filtrele *Categorie produs*
  și *Produs* restrâng tot dashboard-ul.
- *Șantier → categorie*: pe fiecare șantier, ce categorii de lucrări aduc marja.
- Aceeași grupare există în **Construction Site → Reports → Project Report**: *Group By →
  Product Category* și apoi *Product* (sub-task-urile primesc produsul task-ului părinte).
- P&L: carduri pe an, evoluția lunară și contul de profit și pierdere pe trimestre.
- P&L: carduri pe an, evoluția lunară și contul de profit și pierdere pe trimestre.

### 3.9. Starea șantierului în dashboard-uri

| Dashboard | *Stare șantier* implicit |
|-----------|--------------------------|
| Portofoliu șantiere | În execuție |
| Costuri pe categorii, Facturare progresivă, Manoperă / Utilaje / Transport | În execuție + În garanție |
| Aprovizionare materiale, Planificare resurse | În execuție |
| Profitabilitate pe produse și categorii, Fișă șantier, Cash flow șantiere, Intervenții după recepție | toate stările |

Pentru istoric (de exemplu, costurile unui șantier închis anul trecut), alegeți *Închis* sau
goliți filtrul. Raportul *Portofoliu șantiere* din meniu pornește tot cu filtrul *În execuție*;
filtrele *În garanție* și *Închise* sunt în căutare.

### 3.10. Șantiere închise (Conducere)

Doar pentru *Construction Site Administrator*.
1. Cardurile: numărul șantierelor închise (cu valoarea contractelor), costul total și marja
   finală (cu procentul din valoarea realizată).
2. **Marja finală față de plan**: cele mai mari 10 șantiere închise, marjă planificată vs finală.
3. **Rezultat pe șantier**: data recepției, valoarea realizată, marja planificată, marja finală
   și diferența (negativă = sub plan).

### 3.11. Garanție și mentenanță

În raportul *Portofoliu șantiere* sunt coloane opționale noi:

| Coloană | Ce arată |
|---------|----------|
| **Data recepției** | Data închiderii șantierului (cu modulul de închidere). |
| **Sfârșit garanție** | Data recepției + lunile de garanție. |
| **Cost după recepție** | Costurile pe proiect după data recepției; plus intervențiile Field Service de garanție, dacă e instalat *construction_site_dashboard_fsm*. |
| **Zile de garanție rămase** / **Garanție care expiră în 90 de zile** | Cât mai e până la sfârșitul garanției. |
| **Rețineri de recuperat** | Garanțiile de bună execuție active (cu *construction_site_dashboard_guarantee*). |

Dashboard-urile *Șantiere în garanție* și *Intervenții după recepție* sunt descrise în
documentația modulelor *construction_site_dashboard_closing* și *construction_site_dashboard_fsm*.

## 4. Depanare

| Ce vedeți | De ce | Ce faceți |
|-----------|-------|-----------|
| Un dashboard nu apare | Nu aveți grupul necesar sau modulul lui nu e instalat. | Cereți dreptul potrivit (vezi tabelul de la Configurare). |
| Celulele P&L arată eroare | Lipsește dreptul de citire în contabilitate. | Cereți drept de citire *Facturare / Contabilitate*. |
| Un șantier lipsește | Proiectul nu e marcat *Construction Site*, sau filtrul *Stare șantier* îl exclude (de exemplu e *În garanție* sau *Închis*, iar Portofoliul arată doar *În execuție*). | Bifați *Construction Site* pe proiect sau schimbați filtrul *Stare șantier*. |
| Un șantier închis nu are risc | Riscul se calculează doar pentru șantierele în execuție. | Normal. |
| *Încasat* mai mic decât plățile înregistrate | Plata nu e încă reconciliată pe factură (factura e *În plată* până la reconcilierea bancară). | Reconciliați extrasul bancar. |
| *Cost după recepție* gol | Șantierul nu are dată de recepție (fără modulul de închidere sau fără închidere). | Închideți șantierul *Cu garanție*. |
| Progres 0% | Nu există deviz confirmat și nici facturi. | Confirmați devizul și înregistrați situațiile de lucrări. |
| Curba S goală | Nu sunt date în anul ales. | Schimbați anul din *Perioadă*. |
| Cost realizat pe lună gol | Costurile nu au linii analitice pe contul proiectului. | Verificați contul analitic al proiectului pe pontaje și facturi de furnizor. |
| Materiale cu valoare 0 | Materialul nu are cost planificat. | Completați costul unitar planificat pe linia de material. |
| Produs / categorie **None** sau *Fără categorie* | Task-ul nu provine dintr-o linie de comandă de vânzare. | Legați task-ul de linia contractului. |
