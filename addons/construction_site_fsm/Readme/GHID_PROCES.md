# Ghid proces — Șantierul în Field Service

## 1. Descriere
Proiectul șantierului rămâne sursa tuturor informațiilor: după recepție devine proiect Field Service,
iar intervențiile sunt task-urile lui. Field Service le adună cu toate celelalte intervenții.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|-----|---------|------|
| Manager șantier | Face închiderea cu garanție. | Construction Site → Site Closings |
| Dispecer | Planifică intervențiile pe proiectul șantierului. | Field Service |
| Tehnician | Execută, pontează, marchează *Under Warranty* dacă e cazul. | Field Service (mobil) |
| Facturare | Facturează intervențiile fără *Under Warranty*. | Field Service / Vânzări |

## 3. Fazele procesului

1. **Execuție** — proiect de șantier obișnuit.
2. **Recepție cu garanție** — etapa *Warranty*, proiectul devine Field Service.
3. **Intervenții** — task-uri ale șantierului; în garanție (*Under Warranty*) sau facturabile.
4. **Închidere definitivă** — la sfârșitul garanției, proiectul se arhivează.

```mermaid
flowchart LR
    A[Execuție] -->|Închidere cu garanție| B[Etapa Warranty<br/>proiect Field Service]
    B --> C[Intervenții = task-uri ale șantierului]
    C -->|Under Warranty| D[Nefacturat: cost al firmei]
    C -->|fără bifă| E[Facturat clientului]
    B -->|Close Definitively| F[Arhivat]
    B -->|Reopen| A
```

## 4. Când se aplică
Doar la închiderea **cu garanție**. Închiderea definitivă arhivează proiectul fără Field Service.

## 5. Controale și guvernanță
- Trecerea pe Field Service e făcută de închidere (cu sudo) și anulată la redeschidere doar dacă a
  pus-o închiderea (câmpul *Field Service enabled*).
- Drepturile pe intervenții sunt cele native Field Service.

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| La recepție | Închidere cu garanție; verificați durata garanției. |
| La fiecare intervenție | Planificare pe proiectul șantierului; *Under Warranty* dacă e defect în garanție. |
| Lunar | Dashboard-urile *Șantiere în garanție* și *Intervenții după recepție*. |
| La sfârșitul garanției | *Close Definitively*. |
