# Ghid developer — Construction Site l10n RO Stock

## Pentru dezvoltatori

## Dependențe

| Modul | De ce |
|---|---|
| `construction_site` | depozitul de șantier (`createLogistic`, hook `_after_create_logistic_warehouse`), ruta de consum (`_get_consume_route_values`), `consume_loc_id` / `consume_type_id` pe proiect |
| `l10n_ro_stock` | operația de consum a depozitului (`l10n_ro_consume_type_id`), locația *Usage* a companiei |
| `l10n_ro_stock_account` | FIFO pe locație (`_split_for_fifo_assignment`), nota suplimentară (`_create_account_move_ro_extra`) |

## Modele

| Model | Ce adaugă |
|---|---|
| `project.project` | `consume_loc_id`, `consume_type_id` devin related stocate la `warehouse_id.l10n_ro_wh_consume_loc_id` / `l10n_ro_consume_type_id` (scoase din formular, `views/project_view.xml`); `_after_create_logistic_warehouse` creează locația `<Depozit> - Consume` (`production`, sub `view_location_id`) |
| `stock.warehouse` | `l10n_ro_wh_consume_loc_id`; `_get_consume_route_values` construiește ruta din câmpurile RO ale depozitului (`UserError` dacă lipsesc) |
| `project.category` | `l10n_ro_accounting_location_id`; formularul (`views/project_category_views.xml`) nu e încărcat în manifest, iar câmpurile `l10n_ro_accounting_location*` de pe locație nu există în `l10n_ro_stock_account` 19.0, deci ramura e inactivă (protejată cu `fields_get`) |
| `stock.move` | puntea de drepturi (mai jos) |

## Puntea de drepturi (`models/stock_move.py`)

**Problema.** În Odoo standard, Inventar/Utilizator validează ieșirile: `stock_account`
scrie valoarea (`product.value`) și nota contabilă cu `sudo()`. `l10n_ro_stock_account`
19.0 face două scrieri fără `sudo()`:

| Loc | Ce scrie | Eroare pentru Inventar/Utilizator |
|---|---|---|
| `models/fifo/stock_move.py`, `_split_for_fifo_assignment` (create, ~:373) și `_l10n_ro_process_fifo_split` (write, ~:444) | `value_manual` → inversul creează `product.value` | `AccessError` create `product.value` |
| `models/stock_move.py`, `_create_account_move_ro_extra` (~:478) | `account.move` (dare în folosință, aviz de livrare) | `AccessError` create `account.move` |

**Corectura.** Cele două metode rulează `super()` pe `self.sudo()`, iar rezultatul revine
în mediul apelantului:

```python
return super(StockMove, self.sudo())._split_for_fifo_assignment().with_env(self.env)
```

- `with_env(self.env)`, nu `.sudo(False)`: un apelant deja în sudo (de ex.
  `industry_fsm_stock`, `task.sudo()._validate_stock()`) rămâne în sudo; cu
  `.sudo(False)`, `_action_done` din `l10n_ro_stock_account` (`_set_quantity_done`,
  `picked`) scria pe mișcările splitate ca utilizatorul real și pica pentru un tehnician
  fără drept de stoc.
- `sudo()` nu schimbă utilizatorul: `create_uid` și `product.value.user_id` rămân
  utilizatorul care a validat.
- Nu se adaugă ACL pe `product.value`, `product.template` sau `product.product`:
  scrierea directă a `value_manual` rămâne refuzată pentru Inventar/Utilizator.
- Metodele sunt private (nu se apelează prin RPC); dreptul pe documentul de stoc se
  verifică înainte, la `button_validate`.

**Limită cunoscută.** Sudo-ul acoperă toată metoda (citirea stivei FIFO, `_split`,
`create`, `write`, calculul conturilor), nu doar scrierea valorii. O suprascriere
viitoare a `_l10n_ro_process_fifo_split`, `_l10n_ro_update_fifo_split_move_vals`,
`_get_l10n_ro_move_type_account_list_extra` sau `_get_l10n_ro_move_line_vals_list`
rulează și ea în sudo: nu citiți acolo date care cer drepturi. Varianta îngustă (sudo
doar pe `create` / `write` / `account.move.create`) este în corectura propusă pentru OCA.

**Ștergere.** Puntea e temporară. Corectura propusă pentru OCA/l10n-romania 19.0
(`l10n_ro_stock_account` 19.0.1.18.1: sudo pe cele trei scrieri, `with_env` pe mișcările
create, test `tests/test_ro_stock_fifo_stock_user.py`) face testele acestui modul să
treacă și fără punte. După ce versiunea corectată ajunge în stack:

1. ștergeți `models/stock_move.py` și importul din `models/__init__.py`;
2. păstrați `tests/test_fifo_stock_user.py` (devine test de regresie pentru OCA);
3. creșteți versiunea modulului.

**Ordinea de merge.** `naiad_stock_custody` (`test_stock_user_validates_the_reception`)
depinde de punte: întâi `construction_site` 19.0, apoi `naiad-customisations` 19.0 și
19.0-stage.

## Puncte de extensie

- `_after_create_logistic_warehouse(wh)`: apelați `super()` după crearea locației, ca
  `construction_site` să continue cu regulile.
- `_get_consume_route_values()`: valorile rutei de consum; suprascrierea trebuie să
  păstreze `UserError` pentru depozitele fără câmpurile RO.
