# Ghid Utilizator — Management Garanții

## Pentru contabil și responsabil financiar

---

## 1. Ce face modulul

Ține evidența banilor care **nu sunt încă ai nimănui**: sumele reținute din
plățile către subcontractori sau depuse la furnizori, până când lucrarea e
recepționată și garanția se eliberează.

Răspunde la trei întrebări, oricând: **cât s-a reținut**, **cât s-a restituit**,
**cât a mai rămas**.

---

## 2. Configurare

### 2.1 Tipul de garanție — se face o singură dată

**Contabilitate → Configurare → Tipuri de Garanție.**

| Câmp | Ce pui | De ce contează |
|---|---|---|
| **Denumire** și **Cod** | ex. „Garanție de bună execuție", `SMR` | doar identificare |
| **Direcție** | *Primită (de la Client)* sau *Depusă (la Furnizor)* | **decide semnul soldului** |
| **Cont Contabil Implicit** | contul pe care se adună sumele (ex. 4191 sau 2678) | **decide ce intră în sold** |
| **Cont Contabil Despăgubire** | contul pe care se adună penalitățile | cifra *Despăgubiri* |

> **Cele două câmpuri de mai sus sunt miezul.** Soldul se calculează din
> **liniile contabile care ating contul implicit** — indiferent dacă au ajuns
> acolo printr-o factură, un storno sau o notă manuală. Iar semnul vine din
> **direcție**: pentru o garanție primită, banii nu sunt ai noștri, deci contul
> e o datorie; pentru una depusă, e invers.

Greșești direcția → soldurile ies cu semn schimbat. Greșești contul → soldul
rămâne zero, oricâte rețineri ai face.

---

## 3. Pași de utilizare

### 3.1 Constituirea garanției

1. **Contabilitate → Garanții → Nou.**
2. Completează:
   - **Partener** — clientul sau furnizorul;
   - **Tip Garanție** — de aici vin contul și direcția;
   - **Contract / Proiect** — contul analitic, dacă o urmărești pe proiect;
   - **Valută** — implicit cea a companiei;
   - **Dată Expirare** — când ar trebui restituită.
3. Salvează. Garanția primește număr și e în **Ciornă**.
4. Apasă **Activează**.

### 3.2 Reținerile

Reținerile **nu se introduc pe garanție**. Ele apar din contabilitate:

- automat, din decontul de lucrări, dacă ai `project_settlement_guarantee`;
- manual, punând garanția pe o linie de notă contabilă care atinge contul ei.

Soldul se recalculează singur. Se numără **doar notele postate** — o ciornă nu
mișcă nimic.

### 3.3 Cele patru cifre

| Cifră | Ce înseamnă |
|---|---|
| **Total Reținut/Încasat** | cât s-a strâns |
| **Total Restituit** | cât s-a dat înapoi |
| **Total Penalități/Reparații** | cât s-a consumat pe despăgubiri |
| **Sold** | cât mai e de restituit |

### 3.4 Stingerea, la final de contract

**Varianta A — restituire integrală.** Lucrarea e recepționată, nu sunt
reclamații: faci plata către partener, pe contul garanției, și apeși
**Închide/Restituie**.

**Varianta B — compensare cu o penalitate.** A fost o defecțiune și ai emis o
factură de reparație:

1. pe garanția activă, apasă **Stinge cu factură**;
2. alege **factura de reparație** — se oferă doar facturile neplătite ale
   aceluiași partener;
3. sistemul propune suma: **minimul** dintre restul de plată al facturii și
   soldul garanției;
4. apasă **Aplică**.

Se creează o **notă de compensare** care descarcă garanția și stinge factura.
Soldul scade cu suma compensată.

> Dacă încerci să compensezi mai mult decât soldul, sistemul refuză: *„Suma
> depășește soldul disponibil al garanției!"*

**Varianta C — confiscare.** Partenerul n-a remediat: apeși **Confiscă**.
Garanția trece în *Confiscată* și rămâne așa.

---

## 4. Depanare

| Ce vezi | De ce se întâmplă | Ce faci |
|---|---|---|
| **soldul rămâne 0, deși am făcut rețineri** | contul din tipul de garanție nu e cel pe care s-au făcut înregistrările | verifică *Cont Contabil Implicit* pe tipul de garanție |
| **toate cifrele sunt 0 și n-am nicio eroare** | garanția n-are **tip** | alege tipul; fără el nu se poate calcula nimic |
| **soldul are semn schimbat** | direcția e greșită (primită în loc de depusă, sau invers) | corectează direcția pe tipul de garanție |
| **o reținere nu se vede în sold** | nota e în **ciornă** | postează nota |
| **plata de garanție nu apare în sold** | e **corect** — plata atinge banca și creanța, nu contul garanției | nu e o eroare |
| **„Suma depășește soldul disponibil al garanției!"** | compensezi mai mult decât ai | redu suma, sau verifică de ce soldul e mai mic decât credeai |
| **butonul cu liniile contabile nu face nimic** | defect cunoscut — butonul e un ciot | caută liniile în *Contabilitate → Elemente contabile*, filtrate pe garanție |
| **cifrele în valută nu se potrivesc** | garanția e în altă monedă decât liniile | vezi nota de mai jos |

> **Garanțiile în valută.** Când moneda garanției e aceeași cu a liniilor,
> cifrele sunt exacte. Când diferă, sistemul cade pe valoarea în moneda
> companiei, iar cifra e **informativă**. Pentru garanții în valută, verifică
> soldul și în contabilitate.
