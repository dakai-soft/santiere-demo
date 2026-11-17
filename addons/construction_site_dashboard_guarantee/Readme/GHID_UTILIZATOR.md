# Ghid utilizator — Rețineri de garanție în dashboard-uri

## 1. Descriere

Când beneficiarul reține o parte din plăți ca **garanție de bună execuție**, banii se întorc
la firmă abia la final. Modulul aduce aceste sume în dashboard-urile de șantier: pentru fiecare
șantier, cât mai e de recuperat și când expiră prima garanție.

Se instalează singur când sunt instalate *Dashboard-uri șantiere* și *Management Garanții*
(`account_guarantee_mgmt`).

## 2. Configurare

Modulul nu are setări. Legătura dintre garanție și șantier se face prin **contul analitic**:

| Câmp | Unde | Ce face și de ce contează |
|------|------|---------------------------|
| **Contract/Proiect** (cont analitic) | Garanție (*Contabilitate → Garanții → Management Garanții*) | Trebuie să fie **contul analitic al proiectului** șantierului. Fără el, garanția nu apare pe șantier. |
| **Status** | Garanție | Doar garanțiile **Active** intră în calcul. Cele *Ciornă*, *Închise* sau *Confiscate* nu. |
| **Sold (RON)** | Garanție | Suma reținută și încă nerestituită, în moneda companiei. Se calculează din înregistrările contabile ale garanției. |
| **Dată Expirare** | Garanție | Data la care garanția poate fi cerută înapoi. Pe șantier se afișează cea mai apropiată. |

Contul analitic al proiectului se vede pe fișa proiectului (*Setări → Cont analitic*).

## 3. Pași de utilizare

### 3.1. Legarea garanției de șantier
1. Deschideți garanția din *Contabilitate → Garanții → Management Garanții*.
2. La **Contract/Proiect** alegeți contul analitic al proiectului șantierului.
3. Activați garanția (status *Activă*).

### 3.2. Unde apar sumele
| Loc | Ce vedeți |
|-----|-----------|
| *Dashboards → Șantiere în garanție* | Cardul **Rețineri de recuperat** și coloana cu același nume pe fiecare șantier. |
| *Construction Site → Reports → Portofoliu șantiere* | Coloanele opționale **Rețineri de recuperat** și **Expirare reținere** (le afișați din selectorul de coloane). |

### 3.3. La restituire
Când beneficiarul restituie suma, înregistrarea contabilă a restituirii scade soldul. După
închiderea garanției (status *Închisă*) suma nu mai apare pe șantier.

## 4. Depanare

| Ce vedeți | De ce | Ce faceți |
|-----------|-------|-----------|
| *Rețineri de recuperat* = 0 deși există garanție | Garanția nu e *Activă*, nu are contul analitic al proiectului sau nu are tip de garanție (fără tip, soldul e 0). | Completați contul analitic și tipul; activați garanția. |
| Suma apare pe alt șantier | Contul analitic al garanției aparține altui proiect. | Corectați *Contract/Proiect* pe garanție. |
| Suma apare pe două șantiere | Două proiecte folosesc același cont analitic. | Folosiți un cont analitic propriu pentru fiecare șantier. |
| Soldul nu se schimbă după restituire | Înregistrarea restituirii nu e postată sau nu e pe contul garanției. | Postați nota / verificați contul din tipul garanției. |

Modulul nu ridică mesaje de eroare proprii.
