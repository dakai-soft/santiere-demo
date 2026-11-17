# Ghid proces — Rețineri de garanție în dashboard-uri

## 1. Descriere

Reținerile de bună execuție sunt bani câștigați, dar blocați la beneficiar până la finalul
garanției. Modulul le arată pe șantier, ca să fie cerute înapoi la termen.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|-----|---------|------|
| Contabilitate | Creează garanția, o leagă de contul analitic al șantierului, o activează, înregistrează reținerile și restituirile. | Contabilitate → Garanții |
| Manager proiect | Verifică dacă reținerile din contract sunt înregistrate pe șantierul lui. | Portofoliu șantiere |
| Șef de echipă / Conducere | Urmărește reținerile de recuperat pe șantierele în garanție. | Dashboards → Șantiere în garanție |

## 3. Fazele procesului (ciclul de viață)

1. **Contract** — se stabilește procentul și durata garanției de bună execuție.
2. **Garanție creată** — cu contul analitic al proiectului; status *Activă*.
3. **Rețineri** — la fiecare factură/plată reținută, soldul crește.
4. **Urmărire** — soldul și data de expirare apar pe șantier în portofoliu și în
   *Șantiere în garanție*.
5. **Restituire / închidere** — soldul scade; garanția *Închisă* iese din calcul.

```mermaid
flowchart LR
    A[Contract cu reținere] --> B[Garanție Activă<br/>cont analitic = proiect]
    B --> C[Rețineri contabile<br/>sold crește]
    C --> D[Portofoliu / Șantiere în garanție:<br/>Rețineri de recuperat, Expirare]
    D -->|la expirare| E[Cerere de restituire]
    E --> F[Restituire: sold scade]
    F --> G[Garanție Închisă:<br/>iese din calcul]
```

## 4. Când se aplică

- Pentru garanțiile *Active* cu un cont analitic folosit de un proiect marcat *Construction Site*.
- Se adună toate garanțiile active ale contului analitic, indiferent de tipul lor.

## 5. Controale și guvernanță

| Control | Cum e implementat |
|---------|-------------------|
| Acces | Prin dashboard-urile și rapoartele de bază (*Executor*, *Administrator*); garanțiile se gestionează în contabilitate. |
| Doar active | Filtru `state = 'active'` în interogare. |
| Monedă | Soldul în moneda companiei (*Sold (RON)*). |
| Doar citire | Modulul nu modifică garanțiile. |

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| La semnarea contractului | Contabilitatea creează garanția pe contul analitic al șantierului. |
| La fiecare factură cu reținere | Verificarea că reținerea a ajuns pe garanție. |
| Lunar | Revizuirea coloanei *Rețineri de recuperat* și a datelor de expirare. |
| La expirare | Cererea de restituire; după încasare, închiderea garanției. |
