# Ghid Testare — Management Garanții

## Pentru QA și testeri

**Trei teste automate.** Restul — direcția *depusă*, valuta, tranzițiile —
rămâne manual.

```bash
odoo -d <bd> -u account_guarantee_mgmt --test-enable \
     --test-tags /account_guarantee_mgmt --stop-after-init
```

---

## 1. Pregătire

- un **tip de garanție** *primită*, cu cont implicit și cont de despăgubire;
- un **al doilea tip**, *depusă*, pe alte conturi — altfel oglinda nu se testează;
- un partener;
- o factură de client și una de furnizor, neplătite.

---

## 2. Scenarii

### S1 — Reținerea crește soldul · acoperit automat

| Pas | Acțiune | Așteptat |
|---|---|---|
| 1.1 | garanție *primită*, activă | sold 0 |
| 1.2 | factură cu o linie de retenție pe contul garanției, **postată** | *Total Reținut* și *Sold* cresc cu suma |
| 1.3 | lasă factura în **ciornă** | soldul **nu** se mișcă |

**Acoperit automat de:** `test_01_smr_retention_flow`

### S2 — Plata nu contribuie · acoperit automat

| Pas | Acțiune | Așteptat |
|---|---|---|
| 2.1 | plată marcată ca fiind de garanție | soldul **nu** se schimbă |

**Acoperit automat de:** `test_02_payment_guarantee_flow`

> Nu e o scăpare, e intenționat: plata atinge banca și creanța, nu contul
> garanției.

### S3 — Compensarea cu o factură · acoperit automat

| Pas | Acțiune | Așteptat |
|---|---|---|
| 3.1 | garanție cu sold; factură de reparație neplătită | wizardul propune **minimul** dintre restul facturii și sold |
| 3.2 | aplică | se creează o notă de compensare; soldul **scade** |
| 3.3 | încearcă o sumă mai mare decât soldul | *„Suma depășește soldul disponibil al garanției!"* |

**Acoperit automat de:** `test_03_wizard_reconciliation`

> **Testul ăsta e cel care ar fi prins defectul reparat.** Nota wizardului e
> `move_type='entry'`; cât timp soldul se calcula filtrând pe tipuri de factură,
> propria notă a wizardului era invizibilă pentru soldul pe care îl verifica —
> deci compensarea nu putea funcționa niciodată.

### S4 — Direcția *depusă* (oglinda) · MANUAL

| Pas | Acțiune | Așteptat |
|---|---|---|
| 4.1 | garanție *depusă la furnizor*, cu reținere pe contul ei | *Total Reținut* crește — **nu** scade |
| 4.2 | restituire | *Total Restituit* crește, soldul scade |
| 4.3 | compară cu aceleași note pe o garanție *primită* | semnele sunt **inversate** |

> **Neacoperit automat, și e golul cel mai important.** Jumătate din
> funcționalitate — oglinda — n-are niciun test.

### S5 — Ce intră în sold · MANUAL

| Pas | Document | Așteptat |
|---|---|---|
| 5.1 | **notă contabilă manuală** pe contul garanției, cu `guarantee_id` pe linie | intră în sold |
| 5.2 | **storno** pe același cont | intră, cu semn invers |
| 5.3 | linie pe **contul de despăgubire** | intră în *Total Penalități*, nu în sold |
| 5.4 | linie pe **alt cont**, cu `guarantee_id` pe ea | **nu** intră — contul decide, nu legătura |

> 5.4 e subtil și merită verificat: legătura `guarantee_id` singură nu e de
> ajuns. Contul din setup e cel care decide.

### S6 — Setup lipsă sau greșit · MANUAL

| Pas | Acțiune | Așteptat |
|---|---|---|
| 6.1 | garanție **fără tip** | toate cifrele ies **zero**, fără eroare |
| 6.2 | tip cu **alt cont** decât cel folosit în înregistrări | sold 0, oricâte rețineri |
| 6.3 | **direcție greșită** | soldurile au semn inversat |

> 6.1 e intenționat: o excepție ar bloca recompute-ul în masă al tuturor
> garanțiilor. Dar e tăcut — de aceea e în ciclul lunar din ghidul de proces.

### S7 — Valuta · MANUAL

| Pas | Acțiune | Așteptat |
|---|---|---|
| 7.1 | garanție în **moneda companiei**, note la fel | cifrele sunt **exacte** |
| 7.2 | garanție în **altă monedă** decât liniile | cifrele sunt **informative** — verifică în contabilitate |

### S8 — Tranzițiile · MANUAL

| Pas | Acțiune | Comportament **actual** |
|---|---|---|
| 8.1 | din interfață: garanție închisă | butoanele de activare nu apar |
| 8.2 | din cod sau acțiune server: `action_activate()` pe una închisă | ⚠️ **trece**, fără verificare |

### Scenariul 9 — garanția se cere doar pe modelele de garanție

Pregătire: tip de garanție „Depozit chiriaș” cu cont implicit; modelul „Comision
bancar” (cont de cheltuieli, **fără** tip de garanție) și modelul „Încasare
garanție chiriaș” (**Tip garanție** = Depozit chiriaș); un partener **fără**
garanție, cu două linii de extras (−45 comision, +300 încasare).

| Pas | Acțiune | Rezultat așteptat | Test automat |
|---|---|---|---|
| 9.1 | *Bank Matching* → ⋮ pe comision → *Comision bancar* | se reconciliază | `test_ordinary_model_is_not_blocked` |
| 9.2 | ⋮ pe încasarea de 300 → *Încasare garanție chiriaș* | refuz: „Partenerul … nu are o garanție de tip Depozit chiriaș cu suma 300 …” | `test_guarantee_model_requires_guarantee` |
| 9.3 | aceeași încasare → *Comision bancar* | se reconciliază | `test_ordinary_model_is_not_blocked` |
| 9.4 | partener cu garanție Depozit chiriaș de 300 reținut → *Încasare garanție chiriaș* | se reconciliază, contrapartida are garanția | `test_guarantee_model_links_guarantee` |
| 9.5 | garanția de 300 e de alt tip decât al modelului | refuz | `test_guarantee_model_other_type_refused` |

![Model de reconciliere de garanție](images/r1_model_garantie.png)

![Refuzul pe modelul de garanție (9.2)](images/r2_garantie_refuzata.png)

![Ambele tranzacții reconciliate cu modelul obișnuit (9.1, 9.3)](images/r3_final.png)

---|---|---|---|
| 9.1 | *Bank Matching* → ⋮ pe comision → *Comision bancar* | linia se reconciliază (fără „Nu ai garantie…”) | `test_model_without_guarantee_is_not_blocked` |
| 9.2 | la fel, pe încasarea de 300 | se reconciliază | idem |
| 9.3 | model pe contul garanției, partener fără garanție de 300 | se reconciliază, fără garanție legată | `test_model_on_guarantee_account_without_guarantee` |
| 9.4 | model pe contul garanției, garanție cu 300 reținut | contrapartida are garanția legată | `test_model_on_guarantee_account_links_guarantee` |

---

## 3. Regresie minimă înainte de livrare

| Verificare | Cum |
|---|---|
| reținerea și compensarea | S1 → S3, pe date reale |
| oglinda | S4, cu ambele direcții pe aceleași note |
| ce intră în sold | S5.4 — cazul care surprinde |
| soldul vs. contabilitate | compară soldul garanțiilor cu balanța contului |

---

## 4. Ce rămâne de automatizat

În ordinea riscului:

1. **direcția *depusă*** (S4) — jumătate din funcționalitate, zero teste;
2. **ce intră în sold** (S5), mai ales 5.4;
3. **garanțiile în valută** (S7) — greșeala e tăcută;
4. **tranzițiile de stare** (S8).

Toate patru se scriu în `TransactionCase`, fără HTTP.
