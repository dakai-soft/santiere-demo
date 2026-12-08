# Ghid de proces — Cash Flow pe Proiect

## 1. Descriere

Cash flow-ul compară ce s-a promis (planul de încasări și plăți) cu ce s-a întâmplat (facturi,
pontaje) și cu ce s-a achitat. Planul se face o dată, la începutul proiectului, și se ajustează
lunar; realizatul nu se introduce aici — vine singur din contabilitate și din pontaje.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|---|---|---|
| **Project Manager** | planifică încasările (etape, linii de buget) și plățile pe categorii | proiect → *Cash Flow Planning*, *Milestones* |
| **Vânzări** | leagă etapele de liniile comenzii de vânzare | comanda de vânzare, etapa |
| **Contabilitate** | postează facturile cu distribuție analitică pe proiect; înregistrează plățile | facturi, plăți |
| **Contabilitate / Controller** | întreține maparea categoriilor pe conturi și pe categorii de produs | plan de conturi, categorii de produse |
| **Echipa de execuție** | pontează pe sarcinile proiectului | pontaje |
| **Director financiar** | citește raportul, compară lunile, urmărește documentele | *Proiect → Raportare → Cash Flow* |

## 3. Fazele procesului (ciclul de viață)

1. **Configurare (o dată):** maparea categoriei de cash flow pe conturile de cheltuieli și pe
   categoriile de produs.
2. **Planificare:** etapele cu termen și linie de vânzare (încasări), liniile de buget pe
   categorii (plăți).
3. **Înregistrare:** facturile de client și de furnizor, cu distribuție pe contul analitic al
   proiectului; pontajele pe sarcini.
4. **Plată:** încasările și plățile, reconciliate cu facturile.
5. **Analiză:** planificat vs. facturat vs. plătit, pe lună și categorie, până la document.
6. **Ajustare:** planul lunilor următoare se corectează după realizat.

```mermaid
flowchart LR
    C["Configurare<br/>mapare conturi și produse"] --> P["Planificare<br/>etape, linii de buget"]
    P --> I["Înregistrare<br/>facturi, pontaje"]
    I --> Pl["Plată<br/>încasări, plăți"]
    Pl --> A["Analiză<br/>planificat · facturat · plătit"]
    A --> J["Ajustare plan"]
    J --> I
```

De unde vine fiecare coloană:

```mermaid
flowchart TD
    BL["Linii de buget<br/>(manual + etape)"] -->|Planned| R["Raport Cash Flow"]
    AAL["Linii analitice pe contul proiectului<br/>(facturi, pontaje, note)"] -->|Invoiced| R
    AML["Linia facturii:<br/>Categorie Cash Flow"] -->|Category| R
    PAY["Stingerea facturii<br/>(plăți reconciliate)"] -->|Paid| R
```

## 4. Când se aplică

- pe orice proiect cu **cont analitic** (pentru realizat) și cu linii de buget (pentru plan);
- pe proiectele de fit-out, unde alimentează și controlul de buget (`project_fitout_budget`:
  „cheltuit" = facturatul pe plăți);
- lunar, la închiderea lunii și la ședința de cash flow.

## 5. Controale și guvernanță

| Control | Cum |
|---|---|
| Cine planifică | utilizator / manager de proiect (drepturi pe liniile de buget) |
| Cine vede raportul | utilizatorii de proiect, doar citire |
| Realizatul nu se tastează | vine din registrul analitic: o cifră se corectează în documentul sursă |
| Categoria e trasabilă | stă pe linia facturii, vizibilă și corectabilă; regula e documentată |
| Notificări | `project_cash_flow_notification` creează activități cu N zile înainte de scadența liniilor planificate |
| Prospețimea totalurilor stocate | „Invoiced revenue/expense" de pe proiect se recalculează zilnic (cron) sau din butonul de pe proiect |

## 6. Ciclu recomandat

| Moment | Activitate |
|---|---|
| La implementare | Maparea **Categorie Cash Flow** pe conturile 6xx folosite și pe categoriile de produse |
| La semnarea contractului | Etapele cu termen și linie de vânzare; planul de plăți pe categorii și luni |
| Zilnic | Facturile se postează cu distribuție pe proiect; pontajele se completează |
| Săptămânal | Plățile se reconciliază; facturile cu categorie *Other* se verifică |
| Lunar, la închidere | Raportul pe lună și categorie; abaterile se explică pe documente; planul se ajustează |
| La recepție | Ultimele etape și liniile rămase se închid sau se mută |
