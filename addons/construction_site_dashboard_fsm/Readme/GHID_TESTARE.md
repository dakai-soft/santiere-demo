# Ghid testare — Intervenții după recepție

| # | Scenariu | Pași | Rezultat așteptat |
|---|----------|------|-------------------|
| 1 | Doar după recepție | Șantier cu task-uri de execuție, recepție cu garanție, apoi 2 intervenții. | Raportul are doar cele 2 intervenții. |
| 2 | În garanție | Intervenție cu *Under Warranty*, 3 ore la 50/oră. | Facturare *În garanție*, cost 150, stare șantier *În garanție*. |
| 3 | Cost după recepție | Aceleași intervenții (3 h + 1 h). | Portofoliul arată *Cost după recepție* 200. |
| 4 | Facturabilă facturată | Factură de client cu linie pe task. | *Facturat* = valoarea liniei; marjă = facturat − cost. |

## Teste automate — `tests/test_intervention_report.py`

| Test | Scenariu |
|------|----------|
| `test_interventions_after_reception` | 1, 2, 3 |
