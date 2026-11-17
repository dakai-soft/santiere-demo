# Conformitate Legislativă — Management Garanții

## Pentru audit și contabilitate

Modulul ține evidența unor sume care **nu aparțin celui care le deține**. De
aceea tratamentul lor contabil nu e o chestiune de preferință.

---

## 1. Garanția de bună execuție — temeiul

> **Legea zice:**
> *„Garanția de bună execuție se constituie de către contractant în scopul
> asigurării autorității contractante de îndeplinirea cantitativă, calitativă și
> în perioada convenită a contractului de achiziție publică. […] Garanția de
> bună execuție se poate constitui […] prin rețineri succesive din sumele
> datorate pentru facturi parțiale."*
> — HG 395/2016, art. 39–40

**Modulul implementează:** rețineri succesive, acumulate pe un cont dedicat, cu
soldul vizibil oricând. Fiecare reținere e o linie contabilă reală, nu o bifă.

**Conformitate:** `COMPLET` pentru mecanismul de rețineri succesive.
`NEACOPERIT` pentru scrisoarea de garanție bancară — modulul nu o gestionează.

---

## 2. Sumele reținute nu sunt venit

> **Legea zice:**
> *„Sumele reprezentând garanții […] se înregistrează în conturi distincte de
> datorii sau creanțe, după caz, și nu afectează contul de profit și pierdere la
> momentul constituirii."*
> — OMFP 1802/2014, pct. 320 și planul de conturi (4191, 2678)

**Modulul implementează:** contul pe care se acumulează garanția e o **setare a
tipului de garanție**, nu o alegere per document. Direcția stabilește dacă e
datorie sau creanță:

| Direcție | Natura contului | Cont uzual |
|---|---|---|
| **Primită** de la client / subcontractor | **datorie** | 4191 |
| **Depusă** la furnizor | **creanță** | 2678 |

Semnul tuturor cifrelor derivă din direcție, nu din tipul documentului.

**Conformitate:** `COMPLET` — cu condiția ca setup-ul să fie făcut corect.

> ⚠️ **Rezervă de audit:** o garanție **fără tip** are toate cifrele zero, fără
> avertisment. E o alegere tehnică deliberată (o excepție ar bloca recalcularea
> în masă), dar înseamnă că o garanție neconfigurată e **invizibilă** în
> rapoarte. Control de procedură: verificare lunară a garanțiilor fără tip.

---

## 3. Soldul trebuie să corespundă contabilității

> **Legea zice:**
> *„Contabilitatea se ține în limba română și în moneda națională. […] Persoanele
> prevăzute la art. 1 au obligația să efectueze inventarierea generală a
> elementelor de natura activelor, datoriilor și capitalurilor proprii."*
> — Legea 82/1991, art. 3 alin. (1) și art. 7 alin. (1)

**Modulul implementează:** soldul garanției **nu e un câmp tastat**, ci suma
liniilor contabile **postate** care ating contul din setup. Nu există cale prin
care soldul afișat să se despartă de contabilitate printr-o operațiune în
aplicație.

Se numără doar `parent_state == 'posted'`: o notă în ciornă nu mișcă soldul,
exact ca în contabilitate.

**Conformitate:** `COMPLET`.

> **Nota tehnică ce susține afirmația:** apartenența la sold se decide după
> **cont**, nu după tipul documentului. O reținere ajunsă pe o factură, pe un
> storno sau pe o notă manuală e văzută la fel. Dacă s-ar fi filtrat pe tipuri de
> factură, corecțiile — tocmai cazurile în care exactitatea contează mai mult —
> ar fi fost invizibile.

---

## 4. Operațiunile în valută

> **Legea zice:**
> *„Creanțele și datoriile în valută se înregistrează în contabilitate atât în
> lei, cât și în valută."*
> — OMFP 1802/2014, pct. 317

**Modulul implementează:** garanția are monedă proprie și ține soldul în ambele
— `balance` în moneda garanției, `balance_company_curr` în moneda companiei.

**Conformitate:** `PARȚIAL`.

> ⚠️ **Rezervă:** când moneda garanției **diferă** de a liniilor contabile,
> calculul cade pe valoarea în moneda companiei, iar cifra în valuta garanției e
> **informativă**, nu exactă. E scris ca atare în cod. Pentru garanții în
> valută, soldul de referință rămâne cel din contabilitate.
>
> Modulul nu face **reevaluare la curs** a garanțiilor în valută la sfârșit de
> perioadă — asta se face din instrumentele native de contabilitate.

---

## 5. Compensarea

> **Legea zice:**
> *„Compensarea creanțelor și datoriilor […] se poate face numai în condițiile
> prevăzute de lege, iar în contabilitate nu se admite compensarea între
> elemente de activ și de pasiv."*
> — OMFP 1802/2014, pct. 58 (principiul necompensării)

**Modulul implementează:** stingerea unei garanții contra unei facturi de
penalitate **nu** e o compensare tăcută în raportare. Se face printr-o **notă
contabilă reală**, cu două linii — contul garanției și contul de termen al
facturii —, auditabilă ca orice altă notă. Soldurile brute rămân vizibile
separat: *reținut*, *restituit*, *despăgubiri*.

Wizardul refuză compensarea peste soldul disponibil.

**Conformitate:** `COMPLET`.

---

## 6. Restituirea la termen

> **Legea zice:**
> *„Autoritatea contractantă are obligația de a elibera/restitui garanția de
> bună execuție […] în cel mult 14 zile de la data îndeplinirii de către
> contractant a obligațiilor asumate."*
> — HG 395/2016, art. 42 alin. (1)

**Modulul implementează:** câmpul **Dată Expirare** pe garanție, plus registrul
de garanții din care se pot lista garanțiile cu sold nenul și termen depășit.

**Conformitate:** `PARȚIAL` — data există și se poate raporta, dar **nu există
alertă automată** la apropierea termenului. Control de procedură: verificarea
trimestrială din [ghidul de proces](GHID_PROCES.md#7-ciclu-recomandat).

---

## 7. Rezumat pentru auditor

| Cerință | Stare |
|---|---|
| Rețineri succesive, acumulate pe cont dedicat | ✅ |
| Cont distinct de datorii / creanțe, după direcție | ✅ |
| Soldul derivat din contabilitate, nu tastat | ✅ |
| Doar documentele postate intră în sold | ✅ |
| Compensarea prin notă contabilă auditabilă | ✅ |
| Compensare limitată la soldul disponibil | ✅ |
| Evidență în valută | ⚠️ informativă când moneda diferă |
| Alertă la termenul de restituire | ⚠️ inexistentă; control de procedură |
| Garanție fără setup | ⚠️ invizibilă, tăcut |
| Scrisori de garanție bancară | ❌ negestionate |

Rezervele sunt **cunoscute și consemnate**, nu descoperite la audit.
