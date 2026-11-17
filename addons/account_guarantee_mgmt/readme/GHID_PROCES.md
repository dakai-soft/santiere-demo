# Ghid Proces — Management Garanții

## Pentru analiști de business, management și guvernanță

---

## 1. Ce rezolvă

Garanția de bună execuție e o sumă care **nu e a nimănui încă**: reținută din
plățile către subcontractor sau depusă de noi la un furnizor, până la recepția
finală.

Fără evidență, se pierde în două feluri: **nu se restituie** la termen (și
partenerul o cere cu dobândă), sau **se restituie deși fusese consumată** pe o
reparație.

Modulul răspunde, oricând: cât s-a reținut, cât s-a restituit, cât s-a consumat
pe despăgubiri, cât a mai rămas.

---

## 2. Cele două direcții

Nu e o nuanță tehnică — sunt **două situații opuse**:

| | Garanție **primită** | Garanție **depusă** |
|---|---|---|
| De la cine | de la clientul / subcontractorul nostru | de noi, la un furnizor |
| Ce e pentru noi | **datorie** — banii nu sunt ai noștri | **creanță** — banii noștri, la el |
| Riscul dacă o pierdem din evidență | o restituim de două ori, sau o restituim deși fusese consumată | n-o mai cerem înapoi |

Direcția se stabilește **pe tipul de garanție**, o singură dată, și de acolo vine
semnul tuturor cifrelor.

---

## 3. Cine ce face

| Rol | Ce face | Unde |
|---|---|---|
| **Contabil-șef / financiar** | definește tipurile de garanție: cont și direcție | Configurare → Tipuri de Garanție |
| **Financiar** | constituie garanția pe partener și o activează | Contabilitate → Garanții |
| **Contabilitate** | reținerile intră din documente; nu se tastează pe garanție | facturi, note |
| **Project manager** | semnalează defecțiunile care duc la penalitate | în afara modulului |
| **Financiar** | stinge garanția: restituire, compensare sau confiscare | butoanele de pe garanție |

---

## 4. Ciclul garanției

```mermaid
stateDiagram-v2
    direction LR
    state "Ciornă" as D
    state "Activă" as A
    state "Închisă" as C
    state "Confiscată" as X

    [*] --> D: se creează pe partener și tip
    D --> A: „Activează"
    A --> A: rețineri și restituiri<br/>din documente contabile
    A --> C: „Închide/Restituie"<br/>la recepția finală
    A --> X: „Confiscă"<br/>partenerul n-a remediat
    C --> [*]
    X --> [*]
```

**Ce se întâmplă în starea *Activă*** e partea care contează: soldul se mișcă
singur, din documente. Nu există un ecran în care să tastezi „am reținut 5.000".

---

## 5. De unde vin cifrele

```mermaid
flowchart LR
    F["Factură cu linie<br/>de retenție"] --> CT["Contul garanției<br/><i>din setup</i>"]
    N["Notă contabilă<br/>manuală"] --> CT
    S["Storno"] --> CT
    W["Nota wizardului<br/>de compensare"] --> CT
    CT --> SOLD["Soldul garanției"]
    P["Plată de garanție"] -.NU contribuie.-> SOLD
    CD["Contul de<br/>despăgubire"] --> DESP["Total penalități"]

    classDef intra fill:#e6fcf5,stroke:#0ca678,color:#111
    classDef nu fill:#f1f3f5,stroke:#868e96,color:#111
    class F,N,S,W intra
    class P nu
```

**Regula:** intră în sold **tot ce atinge contul garanției**, indiferent pe ce
fel de document a ajuns acolo. Nu tipul documentului decide, ci contul.

De ce contează pentru guvernanță: o reținere poate ajunge pe o factură, pe un
storno sau pe o notă manuală. Dacă evidența ar recunoaște doar facturile,
corecțiile ar fi invizibile, iar soldul ar minți exact în cazurile în care e mai
important să fie corect.

**Plata rămâne în afara soldului**, și e corect: ea atinge banca și creanța, nu
contul garanției.

**Numai notele postate** se numără. O ciornă nu mișcă soldul.

---

## 6. Controale și guvernanță

**Compensarea nu poate depăși soldul.** Wizardul refuză explicit, și propune din
start minimul dintre restul de plată al facturii și soldul disponibil.

**Compensarea lasă urmă contabilă.** Nu e o bifă pe garanție, ci o **notă de
compensare** cu două linii, care descarcă garanția și stinge factura. Se poate
audita ca orice altă notă.

**Setup-ul e centralizat.** Contul și direcția stau pe **tipul** de garanție, nu
pe fiecare garanție în parte: două garanții de același tip nu pot ajunge pe
conturi diferite din neatenție.

### Ce NU e controlat

| Ce | Efect |
|---|---|
| **Tranzițiile nu-și verifică starea de plecare** | butoanele sunt ascunse în formular, dar un apel din cod poate readuce o garanție închisă în activă |
| **Butonul cu liniile contabile** | e un ciot: arată numărul, dar nu deschide nimic |
| **Garanțiile fără tip** | toate cifrele ies zero, tăcut — nu există avertisment |

Consemnate, nereparate — vezi
[Ghid Developer §6](GHID_DEVELOPER.md#6-ce-nu-funcționează-încă).

---

## 7. Ciclu recomandat

| Moment | Activitate |
|---|---|
| la implementare | definește tipurile de garanție: cont și **direcție**, verificate cu contabilul |
| la semnarea contractului | constituie garanția și activeaz-o |
| lunar | verifică soldurile față de balanța contabilă a contului de garanții |
| lunar | caută garanții **fără tip** — cifrele lor sunt zero, tăcut |
| trimestrial | listează garanțiile cu **dată de expirare depășită** și sold nenul — sunt bani de restituit |
| la recepția finală | restituie, compensează sau confiscă |

---

## 8. Unde continuă procesul

| Continuare | Modul |
|---|---|
| reținerea automată din decontul de lucrări | `project_settlement_guarantee` |
| documentul din care se reține | `project_fitout_settlement` |
| plata și reconcilierea | `account` |
