# Management Garanții

Evidența garanțiilor de bună execuție: banii **reținuți** din plățile către
subcontractori sau **depuși** la furnizori, până la eliberarea lor.

Răspunde, oricând, la trei întrebări: cât s-a reținut, cât s-a restituit, cât a
mai rămas.

| | |
|---|---|
| **Versiune** | 19.0.1.0.2 |
| **Licență** | OPL-1 |
| **Autor** | Dakai Soft SRL — https://dakai.ro |
| **Odoo** | 19.0 |
| **Dependențe** | `smart_contract`, `account_accountant`, `accountant` (Enterprise) |

---

## Ce adaugă

- **Două direcții, în oglindă**: garanție **primită** de la client (datorie) și
  **depusă** la furnizor (creanță). Semnul cifrelor vine din direcție.
- **Patru cifre calculate**: reținut, restituit, despăgubiri, sold — derivate
  din contabilitate, nu tastate.
- **Stingere prin compensare** cu o factură de reparație sau penalitate, printr-o
  **notă contabilă reală**, care nu lasă să se compenseze mai mult decât soldul.
- **Tipuri de garanție** ca setup centralizat: cont, cont de despăgubire,
  direcție.
- **Registru de garanții**, ca raport.

### Decizia care ține modulul

**Soldul se decide după CONT, nu după tipul documentului.** Intră în sold tot ce
atinge contul din setup — factură, storno sau notă manuală deopotrivă. Se numără
doar liniile **postate**.

Nu e o subtilitate: cât timp filtrul se făcea pe tipuri de factură, **nota
wizardului de compensare era invizibilă pentru soldul pe care îl verifica** —
deci compensarea nu putea funcționa niciodată. Detalii în
[Ghid Developer §2](readme/GHID_DEVELOPER.md).

O **plată** rămâne, pe drept, în afara soldului: atinge banca și creanța, nu
contul garanției.

---

## ⚠️ Ce NU face, deși s-a scris cândva că face

| Afirmație din documentația veche | Realitatea |
|---|---|
| „Reevaluare … raportare automată a diferențelor de curs în RON" | **Nu există reevaluare.** Când moneda garanției diferă de a liniilor, cifra în valută e **informativă**; soldul de referință rămâne cel din contabilitate. Reevaluarea se face din instrumentele native. |
| „Licență LGPL-3" *(badge)* | Modulul e **OPL-1**, conform manifestului. |

Alte limite cunoscute, consemnate și nereparate:

- **butonul cu liniile contabile e un ciot** — arată numărul, dar nu deschide
  nimic;
- **tranzițiile nu-și verifică starea de plecare** — din cod, o garanție închisă
  poate fi readusă în activă;
- **o garanție fără tip are toate cifrele zero**, tăcut;
- **nu există alertă** la apropierea datei de expirare.

---

## Ce nu include

| Ce | Unde |
|---|---|
| reținerea automată din decontul de lucrări | `project_settlement_guarantee` |
| scrisorile de garanție bancară | — |

---

## Documentație

| Document | Pentru cine |
|---|---|
| [Ghid Utilizator](readme/GHID_UTILIZATOR.md) | contabil, financiar |
| [Ghid Proces](readme/GHID_PROCES.md) | business — cele două direcții, controale |
| [Conformitate](readme/CONFORMITATE_LEGISLATIVA.md) | audit — HG 395/2016, OMFP 1802/2014 |
| [Ghid Testare](readme/GHID_TESTARE.md) | QA — scenarii + cele 3 teste |
| [Ghid Developer](readme/GHID_DEVELOPER.md) | de ce contul decide, nu documentul |
| [Index](readme/README.md) | toți |
