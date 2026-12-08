# Ghid de utilizare — Cash Flow pe Proiect

## 1. Descriere

Raportul de cash flow răspunde la trei întrebări pentru fiecare proiect, lună și categorie:

- **Cât am planificat** să încasăm și să plătim?
- **Cât s-a facturat** efectiv (sau s-a înregistrat ca cost, de exemplu pontajele)?
- **Cât s-a plătit** din ce s-a facturat?

Fiecare cifră duce la documentul ei: linia de buget, etapa, factura, factura de furnizor sau
pontajul. Dintr-un total pe „Echipamente" ajungi, cu două click-uri, la facturile de chirie care
îl compun.

## 2. Configurare

### Pe proiect (tab „Setări")

| Câmp | Ce face |
|---|---|
| **Cash Flow Display** | Afișează pe proiect tabul de planificare, rezumatul financiar și butonul „Cash Flow". Fără el, proiectul nu are notificări de cash flow. |
| **Cont analitic** | Contul din planul „Project" pe care se înregistrează facturile și pontajele proiectului. Se creează singur la crearea proiectului (cu pontaje activate). Fără el, proiectul nu are realizat. |

### Categoria de cash flow a realizatului

Facturile nu au „categorie" de la sine. O primesc pe fiecare linie, în ordinea:

1. **din documentul de proiect** din spatele facturii (cu `project_cost_report` instalat): factura
   SPV a unui decont de subcontractor → *Subcontractori*; comanda făcută dintr-un referat de
   materiale → *Materiale*, dintr-un referat de subcontractare → *Subcontractori*;
2. **din categoria produsului** (sau a primei categorii părinte care are una);
3. **din contul contabil** al liniei;
4. altfel, *Other*. Pontajele sunt mereu *Labor*.

| Unde | Câmp | Exemplu |
|---|---|---|
| Contabilitate → Configurare → Plan de conturi → cont | **Categorie Cash Flow** | 612 Chirii → *Equipment*; 628 Servicii terți → *Subcontractors*; 607 Mărfuri → *Materials*; 641 Salarii → *Labor* |
| Inventar → Configurare → Categorii de produse | **Categorie Cash Flow** | „Materiale de construcții" → *Materials* |
| Linia de factură (coloana opțională pe facturile de furnizor) | **Categorie Cash Flow** | corecția de mână a unei excepții |

> Maparea pusă pe un cont sau pe o categorie de produs se aplică imediat și facturilor deja
> postate — nu trebuie refăcut nimic.

## 3. Pași de utilizare

### 3.1. Planificarea încasărilor

1. Pe proiect, tab **Cash Flow Planning**, adaugă linii cu **Type = Income**: descriere, dată
   (când te aștepți să încasezi), categorie, sumă.
2. Sau creează **etape** (Milestones) legate de o linie de vânzare, cu termen și procent: fiecare
   etapă creează singură o linie de încasare (subtotalul liniei de vânzare × procent).

> Linia etapei se creează **o singură dată**. Dacă schimbi apoi termenul sau procentul etapei,
> corectează și linia de buget.

### 3.2. Planificarea plăților

Pe același tab, linii cu **Type = Expense**, pe categorii: manoperă, materiale, echipamente,
subcontractori, altele. Poți lega linia de o sarcină sau de o etapă.

> Adaugă liniile **din proiect**. Liniile adăugate din fișa sarcinii nu primesc proiect și nu
> apar în raport.

### 3.3. Citirea raportului

**Proiect → Raportare → Cash Flow.** Pivotul pornește pe proiecte (rânduri) și Income/Expense
(coloane), cu trei măsuri:

| Coloana | Ce înseamnă |
|---|---|
| **Planned** | suma liniilor de buget, la data planificată |
| **Invoiced** | suma documentelor înregistrate pe contul analitic al proiectului, fără TVA (plățile cu minus) |
| **Paid** | partea din „Invoiced" stinsă prin plăți, proporțional cu cât s-a achitat din factură |

Deschide din antetul rândului: **Date (Month)**, **Category**, apoi **Document Type** și
**Document**. Exemplu, pentru chirii:

```
Proiect → Expense → Equipment → Vendor Bill → BILL/2026/11/0005
```

### 3.4. De la cifră la document

1. În pivot, click pe o celulă → lista rândurilor care o compun.
2. În listă, coloanele **Document Type**, **Document**, **Partner** (și opțional **Task**,
   **Employee**) arată sursa.
3. Butonul ↗ de la capătul rândului deschide documentul: factura, linia de buget sau pontajul.

### 3.5. Corectarea categoriei unei facturi

1. Deschide factura (din raport, cu ↗).
2. Pe linia facturii, coloana **Categorie Cash Flow** — dacă e postată, treci factura în ciornă
   sau corectează din **Contabilitate → Elemente de jurnal**.
3. Pentru o regulă permanentă, pune categoria pe **cont** sau pe **categoria de produs**, nu pe
   fiecare factură.

## 4. Depanare

| Ce vezi | De ce | Ce faci |
|---|---|---|
| Raportul e gol pentru proiect | proiectul n-are linii de buget, iar pe contul lui analitic nu e nimic înregistrat | verifică **Cont analitic** pe proiect și distribuția analitică pe facturi |
| O linie de buget lipsește din raport | a fost adăugată din fișa sarcinii (fără proiect) sau n-are **Type** | adaug-o din proiect, cu tip completat |
| Totul realizat cade la *Other* | nu există mapare pe conturi sau pe categorii de produs | completează **Categorie Cash Flow** pe conturile de cheltuieli folosite |
| O factură e în altă categorie decât te aștepți | regula: document → produs → cont; categoria produsului bate contul | vezi coloana **Categorie Cash Flow** pe linia facturii; corectează acolo sau în mapare |
| **Paid** e 0 deși factura e plătită | plata n-are notă contabilă (Odoo 19 fără conturi de încasări/plăți în tranzit pe jurnalul de bancă) sau `project_cost_report` nu e instalat | configurează conturile de tranzit pe metodele de plată ale jurnalului |
| **Paid** e mai mare decât banii primiți | factura are reținere de garanție: plătitul se calculează din valoarea brută a lucrărilor | normal; garanția reținută se urmărește în registrul de garanții |
| O plată din octombrie apare în septembrie | plătitul stă pe data facturii, nu pe data plății | citește „Paid" ca „cât din facturile lunii e achitat" |
| Totalul **Planned** pe Income + Expense pare uriaș | plățile planificate sunt pozitive; totalul le adună cu încasările | citește Planned separat pe Income și pe Expense |
| Un storno către client scade *Income* | sensul îl dă documentul: nota de credit client e încasare negativă | normal; filtrează pe **Document Type** |
| Linia unei etape are altă sumă decât etapa | etapa a fost modificată după creare | corectează linia de buget |

## 5. Ce s-a schimbat în 19.0.1.2.0

| Ce | Cum se vede |
|---|---|
| **Semnul** | Suma liniei de buget se introduce **pozitivă**; tipul (Venit / Cheltuială) dă semnul. În raport încasările sunt +, plățile −, deci coloana *Planned* dă soldul planificat. O sumă negativă e refuzată. |
| **Nota de credit către client** | Intră la **încasări**, cu sumă negativă (nu la plăți): sensul vine din document. |
| **Plătitul** | Apare pe rânduri proprii (*Payment*), **la data plății**, cu partea din factură stinsă de plată. Rândul facturii are plătitul 0. |
| **Linia din sarcină** | O linie adăugată din pagina „Cash Flow Planning” a sarcinii primește proiectul sarcinii și apare în raport. |
| **Cont analitic comun** | Dacă mai multe proiecte au același cont analitic, linia fără proiect pe ea nu se atribuie niciunuia (nu se mai dublează). Pontajele (care au proiect) merg la proiectul lor. |
| **Companie** | Raportul și liniile de buget se văd doar în companiile active. |
| **Pontaje** | Utilizatorul de proiect vede doar costul pontajelor proprii; aprobatorul de pontaje și managerul de proiect le văd pe toate. |
| **Moneda proiectului** | Nu mai revine la moneda companiei la schimbarea companiei. |
| **Categoria de cash-flow** | Corecția manuală pe linia facturii rămâne. După schimbarea mapării pe cont sau pe categoria de produs, butonul **Recalculează pe liniile contabile** actualizează liniile nemanuale. |

| Mesaj / simptom | Cauză | Soluție |
|---|---|---|
| „Suma planificată se introduce pozitivă…” | sumă negativă pe linia de buget | introduceți suma pozitivă și alegeți tipul |
| Factura nu apare în raport | contul analitic e comun mai multor proiecte | puneți proiectul pe linie sau un cont propriu proiectului |
| Încasarea apare în altă lună decât factura | plătitul e la data plății | corect: cash-flow-ul urmează banii |
