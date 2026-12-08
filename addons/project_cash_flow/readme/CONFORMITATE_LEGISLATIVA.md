# Conformitate legislativă — Cash Flow pe Proiect

## Încadrare

Modulul produce un **raport de gestiune** (contabilitate managerială), nu un document fiscal sau
contabil. Nu emite, nu modifică și nu stornează documente; citește registrul analitic și starea
de plată a facturilor.

| Cerință | Situație |
|---|---|
| Legea contabilității nr. 82/1991 — documente justificative | Nu se aplică: raportul nu e document justificativ. Fiecare cifră trimite la documentul justificativ (factură, notă) |
| OMFP 1802/2014 — contabilitatea de gestiune | Raportul e un instrument opțional de gestiune; categoriile de cash flow nu înlocuiesc planul de conturi |
| Codul fiscal — TVA, inclusiv taxarea inversă (art. 331) | Sumele sunt **fără TVA** (registrul analitic se face pe baza impozabilă); taxarea inversă nu schimbă facturatul |
| e-Factura / SPV | Nu se aplică direct; facturile primite din SPV intră în raport după postare, ca orice factură de furnizor |
| GDPR | Raportul afișează angajatul pe rândurile de pontaj (date deja accesibile în pontaje); drepturile de acces sunt cele ale proiectului |

## Ce trebuie știut la interpretare

- **Plătitul** e proporțional cu stingerea facturii, nu suma încasată efectiv: pe facturile cu
  reținere de garanție, plătitul include partea reținută. Situația garanțiilor se urmărește în
  `account_guarantee_mgmt`.
- **Categoria de cash flow** e o clasificare internă, corectabilă; nu are efect contabil.
