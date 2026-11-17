# Ghid proces — Intervenții după recepție

## 1. Descriere
Raportare peste procesul nativ Field Service al șantierului: nu introduce date noi.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|-----|---------|------|
| Tehnician | Pontează, bifează *Under Warranty* dacă e cazul. | Field Service |
| Șef de echipă | Urmărește costul garanției și intervențiile. | Dashboard |
| Conducere | Compară costul garanției cu marja șantierului. | Dashboard, *Șantiere în garanție* |

## 3. Fazele procesului
1. Recepție cu garanție → șantierul devine Field Service.
2. Intervenții = task-uri create după recepție.
3. Pontaje → cost; facturi pe task → facturat.
4. Dashboard: totaluri, pe lună, pe șantier.

```mermaid
flowchart LR
    A[Task Field Service al șantierului<br/>creat după recepție] --> B{Under Warranty?}
    B -->|da| C[Cost în garanție]
    B -->|nu| D[Facturabilă: facturat − cost]
    C & D --> E[Dashboard Intervenții după recepție]
    C --> F[Cost după recepție<br/>în Șantiere în garanție]
```

## 4. Când se aplică
Pentru șantierele cu închidere (recepție) și bifa *Field Service*.

## 5. Controale și guvernanță
- Raport doar de citire; reguli multi-company.
- Costul intervențiilor e pe contul analitic al șantierului, deci intră o singură dată în
  *Cost după recepție* (fără calcul separat).

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| Săptămânal | Verificarea intervențiilor deschise și a celor în garanție. |
| Lunar | Costul garanției pe șantier; facturarea intervențiilor facturabile. |
