# Ghid proces — Dashboard-uri șantiere

## 1. Descriere

Dashboard-urile nu introduc date noi. Ele citesc ce există deja în proiecte, task-uri, devize,
situații de lucrări, facturi și plăți, și le transformă în indicatori pe care conducerea îi
urmărește periodic. Calitatea lor depinde de cât de la zi sunt aceste documente.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|-----|---------|------|
| Manager proiect | Ține la zi devizul, situațiile de lucrări, pontajele și resursele pe task-uri. | Construction Site → proiect / task-uri, Devize |
| Șef de echipă (*Executor*) | Urmărește portofoliul, explică abaterile pe șantierele lui. | Dashboards → Portofoliu șantiere |
| Contabilitate | Emite și postează facturile pe task-uri, înregistrează încasările. | Facturare |
| Conducere (*Administrator*) | Analizează portofoliul, profitabilitatea pe produse și P&L-ul; decide măsuri. | Dashboards → toate |
| Conducere (*Administrator*) | Compară marja finală a șantierelor închise cu cea planificată. | Dashboards → Șantiere închise |
| Administrator de șantier | Închide șantierul (cu garanție / definitiv): schimbă starea șantierului în rapoarte. | Șantier → Închideri șantier |

## 3. Fazele procesului (ciclul de viață)

1. **Contract**: comanda de vânzare confirmată; fiecare linie devine un task principal (produs părinte).
2. **Buget**: resursele planificate pe task-uri dau costul planificat; devizul confirmat dă contractatul.
3. **Execuție**: pontaje, ore utilaje, km transport, achiziții → cost realizat.
4. **Situații de lucrări**: executatul cumulat → progres și valoare realizată.
5. **Facturare și încasare**: facturile pe task-uri → facturat; plățile → încasat.
6. **Analiză**: dashboard-urile calculează progresul, bugetul pentru progres, costul estimat la final,
   marjele și nivelul de risc (doar pentru șantierele *În execuție*).
7. **Garanție**: după recepție, starea devine *În garanție*; se urmăresc costul după recepție,
   expirarea garanției și reținerile de recuperat.
8. **Închis**: proiect arhivat sau închidere definitivă; șantierul rămâne în rapoarte ca istoric
   (marja finală în *Șantiere închise*).

```mermaid
flowchart LR
    A[Comandă vânzare] --> B[Task-uri principale\nprodus părinte]
    B --> C[Buget: cost planificat]
    D[Deviz confirmat] --> E[Contractat]
    F[Pontaje, utilaje,\ntransport, achiziții] --> G[Cost realizat]
    H[Situații de lucrări] --> I[Executat / progres]
    J[Facturi, plăți] --> K[Facturat / încasat]
    C & E & G & I & K --> L[Portofoliu + produs:\nmarje, risc]
    M[Registrul contabil] --> N[P&L companie]
```

Starea șantierului:

```mermaid
stateDiagram-v2
    [*] --> InExecutie: proiect activ
    InExecutie --> InGarantie: închidere Cu garanție / etapa Garanție
    InExecutie --> Inchis: închidere definitivă / arhivare
    InGarantie --> Inchis: Închide definitiv
    Inchis --> InExecutie: Redeschide / dezarhivare
    InExecutie: În execuție (cu risc)
    InGarantie: În garanție
    Inchis: Închis (istoric)
```

## 4. Când se aplica

- Pentru orice proiect marcat **Construction Site**, inclusiv cele arhivate sau închise (ca istoric,
  cu starea *Închis*). Fiecare dashboard are o stare implicită în filtrul *Stare șantier*.
- Riscul se calculează doar pentru șantierele *În execuție*.
- Progresul vine din devize și situații de lucrări când modulul de devize e instalat; altfel din
  facturat / venit planificat.
- P&L-ul se aplică la nivel de companie, indiferent de proiecte.

## 5. Controale și guvernanță

- **Acces**: Portofoliu și *Garanție și mentenanță* — *Executor* și *Administrator*;
  Profitabilitate pe produse, P&L și Șantiere închise — doar *Administrator*. Rapoartele sunt doar de citire.
- **Stare unică**: toate rapoartele folosesc aceeași regulă de stare (`construction.site.state.mixin`),
  deci filtrul *Stare șantier* dă aceleași șantiere peste tot.
- **Încasat**: doar plățile reconciliate pe factură; plățile încă *În plată* (nereconciliate
  bancar) nu sunt numărate.
- **Multi-company**: fiecare utilizator vede doar companiile permise; proiectele fără companie
  sunt vizibile tuturor.
- **Fără dublări**: venitul și costul total vin din task-urile principale, iar costurile pe categorii
  din toate task-urile, pentru că fiecare are doar liniile proprii.
- **Praguri de risc**: definite în cod (10% cost, 5 puncte marjă, 10% executat nefacturat,
  30% neîncasat) și modificabile prin extindere.

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| Zilnic | Pontaje și ore de utilaje introduse pe task-uri. |
| Zilnic | Echipa de șantier verifică *Aprovizionare materiale*: materiale întârziate și de recepționat. |
| Săptămânal | Șeful de echipă verifică Portofoliul (roșu / chihlimbar, coloana *Motiv*) și *Fișa șantier* pentru fiecare șantier al lui. |
| Săptămânal | Șeful de echipă verifică *Manoperă / Utilaje / Transport* și *Planificare resurse*. |
| La fiecare situație de lucrări | Situația confirmată, factura emisă; se verifică *Executat nefacturat*. |
| Lunar | Financiar: *Cash flow șantiere* (curba S) și *Facturare progresivă* (executat nefacturat). |
| Lunar | Conducerea analizează *Costuri pe categorii*, *Profitabilitate pe produse* și *P&L*; decide măsuri. |
| Lunar | Șeful de echipă verifică *Șantiere în garanție*: garanțiile care expiră și costul după recepție. |
| La închiderea unui șantier | Conducerea verifică marja finală în *Șantiere închise*. |
| La închiderea anului | P&L-ul anual, comparat cu anul anterior. |
