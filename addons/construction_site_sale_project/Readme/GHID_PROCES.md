# Ghid proces — Șantier din comanda de vânzare

## 1. Descriere

Contractul cu beneficiarul se încheie pe **comanda de vânzare**. La confirmarea ei, modulul
creează șantierul: proiect cu numele lucrării (*Obiectiv*), manager de proiect, depozit, cont
analitic, sarcini cu valoarea liniilor de serviciu și materiale planificate pe sarcinile
secțiunilor. De aici încolo șantierul urmează procesele din `construction_site` (aprovizionare,
consum, decont).

## 2. Cine, ce face

| Rol | Responsabilitate | Unde |
|-----|------------------|------|
| Administrator | Marchează serviciile care creează șantier; alege dacă se creează obiectivul principal și numele lui; completează limba clienților | *Vânzări → Produse*; *Setări → Șantier*; fișa clientului |
| Agent de vânzări | Construiește oferta pe secțiuni; scrie descrierea lucrării pe liniile de serviciu | *Vânzări → Comenzi* |
| Responsabil contract (cine confirmă) | Confirmă comanda; dă numele șantierului și alege managerul de proiect | Comandă → **Confirmă** → *Set Construction Project Name* |
| Manager de proiect | Preia șantierul creat în numele lui; verifică sarcinile, valorile și materialele | *Proiect → șantierul* |

## 3. Fazele procesului (ciclul de viață)

1. **Pregătire** — serviciul de construcții are *Crează proiect de construcții*; clientul are
   limba completată.
2. **Ofertare** — oferta are serviciul de construcții, secțiuni pe părți de lucrare, servicii cu
   descriere și materiale.
3. **Confirmare** — dacă lipsește obiectivul, fereastra cere numele șantierului și managerul de
   proiect; apoi comanda se confirmă.
4. **Creare șantier** (automat, în numele managerului ales):
   - proiect = *Obiectiv*, marcat șantier, cu depozitul comenzii; cont analitic = *Obiectiv*;
   - obiectivul principal (dacă e activ în setări);
   - o sarcină pe linie de serviciu: nume din descriere (în limba clientului), *Subtotal sarcină*
     = subtotalul liniei;
   - materialele: fără livrare, resurse planificate pe sarcina secțiunii (sau *Products Task*).
5. **Execuție** — procesele șantierului (`construction_site` și modulele lui).

```
Ofertă (secțiuni, servicii, materiale)
        │ Confirmă
        ▼
Are obiectiv? ── nu ──► Set Construction Project Name (nume + manager) ──┐
        │ da                                                              │
        ▼◄────────────────────────────────────────────────────────────────┘
Comandă confirmată
        ├─► Proiect „Obiectiv” (șantier, depozit, manager) + cont analitic
        ├─► Sarcini din servicii (nume din descriere, valoarea liniei)
        └─► Materiale → resurse planificate pe sarcinile secțiunilor (fără livrare)
```

## 4. Când se aplică

- La confirmarea oricărei comenzi cu un serviciu marcat *Crează proiect de construcții*.
- Regulile pentru sarcini (valoare, nume din descriere în limba clientului) se aplică tuturor
  sarcinilor create din linii de serviciu, cu sau fără obiectiv.
- Nu se aplică liniilor de serviciu cu șablon de sarcină (*Task Template*): Odoo creează sarcina
  din șablon.

## 5. Controale și guvernanță

- Comanda cu serviciu de construcții nu se confirmă fără *Obiectiv* și fără manager de proiect.
- Managerul ales creează proiectul (cu drepturi ridicate, fiindcă nu are neapărat drept de
  vânzări); un utilizator de portal (confirmare online) nu devine manager.
- Numele sarcinii nu depinde de limba celui care confirmă: aceeași comandă dă aceleași sarcini
  pentru orice utilizator.
- Materialele comenzilor de construcții nu pleacă din depozit prin livrare: se consumă prin
  documentele șantierului.

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| La punerea în funcțiune | Marcați serviciile de construcții; verificați setarea obiectivului principal; completați limba clienților |
| La ofertare | Câte o secțiune pe parte de lucrare; o singură linie de descriere sub fiecare serviciu |
| La confirmare | Nume de șantier clar și manager de proiect corect |
| Imediat după confirmare | Managerul de proiect verifică sarcinile, *Subtotal sarcină* și materialele planificate |
