# Ghid testare — Șantierul în Field Service

| # | Scenariu | Pași | Rezultat așteptat |
|---|----------|------|-------------------|
| 1 | Închidere cu garanție | Închideți un șantier *With Warranty*. | Proiectul e în etapa *Warranty* și bifat *Field Service*; închiderea are *Field Service enabled*. |
| 2 | Intervenție | Creați un task în proiectul șantierului. | Apare în aplicația Field Service. |
| 3 | Redeschidere | *Reopen* pe închidere. | *Field Service* se debifează. |
| 4 | Proiect deja Field Service | Bifați manual *Field Service*, apoi închidere cu garanție și redeschidere. | Bifa rămâne. |
| 5 | Închidere definitivă | Închidere *Definitive*. | Proiect arhivat, *Field Service enabled* nebifat. |

## Teste automate — `tests/test_fsm_site.py`

| Test | Scenariu |
|------|----------|
| `test_warranty_closing_makes_site_fsm` | 1, 2, 3 |
| `test_already_fsm_site_stays_fsm` | 4 |
| `test_definitive_closing_does_not_touch_fsm` | 5 |
