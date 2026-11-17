# Ghid developer — construction_site_fsm

## Arhitectură
Un singur model extins: `construction.site.closing` (`models/construction_site_closing.py`).

| Element | Descriere |
|---------|-----------|
| `fsm_enabled` (Boolean, readonly) | Închiderea a bifat `project.is_fsm`. |
| `_close_site()` | După `super()`: la `closing_type == 'warranty'` și proiect ne-FSM, `project.is_fsm = True` (sudo), `fsm_enabled = True`, mesaj pe proiect. |
| `_reopen_site()` | După `super()`: dacă `fsm_enabled`, `project.is_fsm = False`. |

Compania proiectului se completează nativ de `industry_fsm` (`_compute_company_id`), cerută de
constrângerea `_company_id_required_for_fsm_project`.

## Fără câmpuri noi pe task
Intervenția e task nativ al proiectului; garanția = `under_warranty` din `industry_fsm_sale`.

## Puncte de extensie
`_close_site` / `_reopen_site` (din `construction_site_closing`) pentru alte tipuri de închidere.
