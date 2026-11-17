# Ghid proces — Dashboard șantiere în garanție

## 1. Descriere

După recepția lucrărilor, șantierul nu mai e în execuție, dar firma răspunde încă pentru
calitatea lucrării. Modulul face vizibilă această perioadă: starea *În garanție*, costul
garanției, reținerile de recuperat și termenele de expirare.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|-----|---------|------|
| Administrator de șantier | Închide șantierul *Cu garanție*, stabilește lunile de garanție; la final *Închide definitiv*. | Șantier → Închideri șantier |
| Manager proiect / tehnician | Înregistrează pe proiect costurile remedierilor (pontaje, materiale, facturi furnizor). | Proiect, pontaje, achiziții |
| Șef de echipă (*Executor*) | Urmărește garanțiile care expiră și costurile după recepție. | Dashboards → Șantiere în garanție |
| Contabilitate | Urmărește reținerile de bună execuție și cere restituirea la termen. | Garanții, Dashboards |
| Conducere | Compară costul garanției cu marja obținută; decide măsuri. | Dashboards → Șantiere în garanție, Șantiere închise |

## 3. Fazele procesului (ciclul de viață)

1. **Execuție** — șantierul activ, fără închidere: *În execuție*, cu semafor de risc.
2. **Recepție** — închidere *Cu garanție*: data închiderii = data recepției, sfârșitul garanției
   = data + lunile de garanție. Starea devine *În garanție*; riscul nu se mai calculează.
3. **Garanție** — costurile de după recepție se adună în *Cost după recepție*; zilele rămase
   scad; la 90 de zile garanția intră în lista *expiră în curând*.
4. **Final de garanție** — *Închide definitiv*: proiectul se arhivează, starea devine *Închis*.
   Șantierul rămâne în rapoarte (istoric) și în dashboard-ul *Șantiere închise*.

```mermaid
flowchart LR
    A[Șantier activ<br/>În execuție] -->|Închidere Cu garanție| B[În garanție]
    A -->|Închidere Definitivă<br/>sau proiect arhivat| D[Închis]
    B -->|costuri după recepție| C[Cost garanție]
    B -->|≤ 90 zile rămase| E[Expiră în curând]
    B -->|Închide definitiv| D
    D -->|Redeschide| A
```

## 4. Când se aplică

- Pentru proiectele marcate *Construction Site*, după instalarea ambelor module.
- Starea *În garanție* apare și fără document de închidere, dacă proiectul e mutat manual în
  etapa *Garanție* (atunci nu există dată de recepție și sfârșit de garanție).
- Se ia în calcul ultima închidere *Închisă* a proiectului.

## 5. Controale și guvernanță

| Control | Cum e implementat |
|---------|-------------------|
| Acces la dashboard | Grupul *Construction Site Executor* (și superiorii). |
| Sursă unică pentru stare | Aceeași expresie SQL în toate rapoartele (`construction.site.state.mixin`). |
| Date doar de citire | Rapoartele nu modifică înregistrări. |
| Multi-companie | Regulile rapoartelor de bază: fiecare vede companiile permise. |
| Durata garanției | Se modifică doar pe închidere, până la închiderea definitivă; modificarea e urmărită în chatter. |

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| La recepția lucrărilor | Închidere *Cu garanție*, cu lunile din contract. |
| Lunar | Șeful de echipă verifică lista: roșu / chihlimbar și costul după recepție. |
| Lunar | Contabilitatea verifică *Rețineri de recuperat* și termenele lor. |
| Cu 90 de zile înainte de expirare | Planificarea verificării finale și a recepției finale. |
| La expirare | Recepția finală, cererea de restituire a reținerilor, *Închide definitiv*. |
| Anual | Conducerea compară costul garanțiilor cu marja șantierelor (*Șantiere închise*). |
