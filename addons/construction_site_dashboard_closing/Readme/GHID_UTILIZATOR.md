# Ghid utilizator — Dashboard șantiere în garanție

## 1. Descriere

Modulul leagă **închiderea șantierului** de **dashboard-urile de șantier**. Se instalează singur
când sunt instalate ambele module (*Dashboard-uri șantiere* și *Închidere șantier*).

Ce aduce:

1. **Starea șantierului** din toate rapoartele și dashboard-urile se ia din documentul de închidere:

   | Stare | Când |
   |-------|------|
   | **Închis** | Proiectul e arhivat sau șantierul a fost închis definitiv. |
   | **În garanție** | Șantierul a fost închis *Cu garanție* sau proiectul e în etapa *Garanție*. |
   | **În execuție** | În rest. |

2. Dashboard-ul **Șantiere în garanție**, în secțiunea *Șantiere — Garanție și mentenanță*:
   câte șantiere sunt în garanție, cât a costat garanția până acum, ce rețineri mai sunt de
   recuperat și când expiră fiecare garanție.

## 2. Configurare

Nu are setări. Datele vin din documentul **Închidere șantier**:

| Câmp (pe închidere) | Ce face și de ce contează aici |
|---------------------|--------------------------------|
| **Tipul închiderii** | *Cu garanție* trece șantierul în starea *În garanție*; *Definitivă* îl trece în *Închis*. |
| **Garanție (luni)** (*Warranty (months)*) | Durata garanției (implicit 24 de luni). Din ea se calculează sfârșitul garanției. |
| **Data închiderii** | Considerată **data recepției**. Costurile de după această dată intră în *Cost după recepție*. |
| **Sfârșit garanție** (*Warranty End Date*) | Data închiderii + lunile de garanție. Ordonează lista și numără zilele rămase. |

| Cine | Vede |
|------|------|
| *Construction Site Executor* (șef de echipă) și *Construction Site Administrator* | Dashboard-ul *Șantiere în garanție* |

Coloana **Rețineri de recuperat** se completează doar dacă e instalat modulul de garanții
(*construction_site_dashboard_guarantee*, cu *account_guarantee_mgmt*); altfel e 0.

## 3. Pași de utilizare

### 3.1. Deschiderea dashboard-ului

```
Dashboards → Șantiere — Garanție și mentenanță → Șantiere în garanție
```

Filtrele din bara de sus: **Șantier**, **Manager proiect**, **Client**.

### 3.2. Cardurile

| Card | Ce arată |
|------|----------|
| **Șantiere în garanție** | Numărul șantierelor în garanție; sub valoare: câte expiră în următoarele 90 de zile. |
| **Cost după recepție** | Costurile înregistrate pe proiect după data recepției (remedieri, intervenții). Este costul garanției, suportat de firmă. |
| **Rețineri de recuperat** | Suma reținută de beneficiari ca garanție de bună execuție și încă nerestituită. |

### 3.3. Lista *Garanții în ordinea expirării*

Șantierele în garanție, de la cea care expiră prima. Coloane: șantier, client, data recepției,
sfârșitul garanției, **zile rămase**, cost după recepție, rețineri de recuperat.

- **Roșu**: mai puțin de 30 de zile rămase — pregătiți recepția finală și închiderea definitivă.
- **Chihlimbar**: cel mult 90 de zile — planificați verificarea finală și cererea de restituire
  a reținerilor.

### 3.4. Graficele *Cost și expirări*

- **Cost după recepție pe șantier**: unde costă cel mai mult garanția.
- **Garanții care expiră, pe luni**: câte garanții se termină în fiecare lună (planificarea
  recepțiilor finale).

Click pe un grafic sau pe un titlu deschide raportul *Portofoliu șantiere*.

### 3.5. Starea în celelalte dashboard-uri

Filtrul global **Stare șantier** din celelalte dashboard-uri folosește aceeași regulă. Un șantier
închis *Cu garanție* dispare din *Portofoliu* (implicit *În execuție*) și apare aici; riscul
(semaforul) nu se mai calculează pentru el.

## 4. Depanare

| Ce vedeți | De ce | Ce faceți |
|-----------|-------|-----------|
| Șantierul nu apare în *Șantiere în garanție* | Închiderea nu e în starea *Închis* sau are tipul *Definitivă*; ori proiectul nu e marcat *Construction Site*. | Verificați documentul de închidere: tip *Cu garanție*, stare *Închis*. |
| Șantierul apare *Închis*, deși e în garanție | Proiectul a fost arhivat manual sau s-a apăsat *Închide definitiv*. | Dacă a fost greșit: *Redeschide* închiderea sau dezarhivați proiectul. |
| *Sfârșit garanție* gol | Închiderea nu e *Cu garanție* sau nu e încă închisă. | Închideți șantierul cu tipul *Cu garanție*. |
| *Cost după recepție* 0 | Nu există costuri pe contul analitic al proiectului după data recepției. | Înregistrați pontajele / facturile de remediere pe proiectul șantierului. |
| *Rețineri de recuperat* 0 | Modulul de garanții nu e instalat sau garanția nu e activă / nu are contul analitic al proiectului. | Verificați garanția: stare *Activă*, cont analitic = contul proiectului. |
| Dashboard-ul nu apare | Nu aveți grupul *Construction Site Executor*. | Cereți dreptul. |

Modulul nu ridică mesaje de eroare proprii.
