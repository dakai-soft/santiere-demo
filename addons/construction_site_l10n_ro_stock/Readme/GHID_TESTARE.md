# Ghid testare — Construction Site l10n RO Stock

## Pentru QA și echipa de implementare

## Rulare teste automate

```bash
odoo-bin -d <db> --addons-path=<...> -u construction_site_l10n_ro_stock \
    --test-enable --test-tags=/construction_site_l10n_ro_stock --stop-after-init
```

Testele sunt în `tests/test_fifo_stock_user.py`, clasa `TestFifoStockUser`
(`post_install`, `-at_install`, companie cu plan de conturi RO).

## Date de test

- companie RO cu FIFO pe locație (`fifo_per_location`);
- produs *Material* FIFO, evaluare perpetuă: două recepții de câte 5 buc., la 10 și la 20;
- produs *Material AVCO* cost mediu, evaluare perpetuă: o recepție de 5 buc. la 10;
- locația de consum *Site Consume* (producție) și operațiile de consum și de dare în
  folosință ale depozitului (create în test, dacă lipsesc);
- utilizatori: *Inventar/Utilizator* (`stock.group_stock_user`) și un utilizator intern
  fără drept de stoc (`base.group_user`).

## Scenarii

| # | Scenariu | Pași | Rezultat așteptat | Test automat |
|---|---|---|---|---|
| 1 | Consum dintr-un strat | Inventar/Utilizator: bon de consum 3 buc. *Material*, *Validează* | bon *Efectuat*, valoare 30 | `test_stock_user_consumes_one_layer` |
| 2 | Consum din două straturi | Inventar/Utilizator: bon de consum 8 buc. | bon *Efectuat*, 2 mișcări (5 × 10 + 3 × 20), valoare 110; 2 valori (`product.value`) cu autor = utilizatorul de stoc | `test_stock_user_consumes_two_layers` |
| 3 | Apelant în sudo, fără drept de stoc | bon de consum 8 buc. validat de un utilizator intern printr-un apelant în sudo (ca FSM: `task.sudo()._validate_stock()`) | bon *Efectuat*, 2 mișcări, valoare 110 | `test_sudo_caller_consumes_two_layers` |
| 4 | Ajustare manuală de valoare | Inventar/Utilizator modifică valoarea manuală a unei mișcări validate (99) | eroare de acces pe `product.value` | `test_manual_value_stays_manager_only` |
| 5 | Dare în folosință | Inventar/Utilizator: dare în folosință 3 buc. *Material AVCO* | transfer *Efectuat*, tip `usage_giving`; notă suplimentară postată, autor = utilizatorul de stoc, 8035 debit 30 / credit 30 | `test_stock_user_gives_into_use` |
| 6 | Generare depozit de șantier | *Generează Depozit Șantier* pe un proiect de șantier | locația `<Depozit> - Consume` și ruta `<Depozit>: Consume`; proiectul are locația și operația de consum ale depozitului | verificare manuală |

## Rezultat înainte / după puntea din `models/stock_move.py`

| Variantă | Rezultat | Erori |
|---|---|---|
| fără punte | 4 erori din 5 | `product.value` (1, 2, 4), `account.move` (5) |
| punte inițială (42bd58a: `.sudo(False)`, doar FIFO) | 2 erori din 5 | `stock.move` la `_set_quantity_done` (3), `account.move` (5) |
| punte actuală (`with_env`, FIFO + notă suplimentară) | 0 erori din 5 | — |
| fără punte, cu corectura propusă pentru OCA `l10n_ro_stock_account` | 0 erori din 5 | — |

Ultima linie arată că testele rămân valabile și după ștergerea punții. Testul de
recepție în custodie de către Inventar/Utilizator este în
`naiad_stock_custody/tests/test_custody.py` (`test_stock_user_validates_the_reception`)
și depinde de această punte.

## Uz intern (obiecte de inventar, scule)

| Scenariu | Rezultat așteptat | Test |
|---|---|---|
| Aprovizionare cu o linie *Work* (ciment) și una *Internal Use* (bormașină), același furnizor | 2 comenzi de achiziție; cea *Internal Use* are operația *Internal Use Receipts*; recepția în `<Depozit>/Internal Use`, 2 buc. | `construction_site/tests/test_internal_use.py::test_internal_use_on_its_own_purchase_order` |
| Linie *Internal Use* spre alt depozit | eroare | `test_internal_use_needs_the_site_warehouse` |
| Locația *Internal Use* a unui depozit RO | conturi 303 / 603; *Utilizare* pornește din ea | `tests/test_internal_use_ro.py::test_internal_use_accounts` |
| Comandă *Internal Use* 2 × 100, recepție, factură, dare în folosință | factura pe 303; darea în folosință 603 = 303 (200) și 8035 (200) | `test_receipt_on_303_and_usage_giving_on_603` |
