# Ghid testare — Rețineri de garanție în dashboard-uri

## Scenarii manuale

| # | Scenariu | Pași | Rezultat așteptat |
|---|----------|------|-------------------|
| 1 | Garanție activă | Proiect-șantier cu cont analitic; garanție activă pe acel cont, sold 500. | Portofoliu: *Rețineri de recuperat* = 500; *Expirare reținere* = data garanției. |
| 2 | Garanție închisă | A doua garanție, *Închisă*, sold 500, pe același cont. | Suma rămâne 500 (doar cele active). |
| 3 | Mai multe garanții active | Două garanții active, expirări diferite. | Soldurile se adună; *Expirare reținere* = cea mai apropiată dată. |
| 4 | Fără cont analitic | Garanție activă fără *Contract/Proiect*. | Nu apare pe niciun șantier. |
| 5 | Dashboard | *Dashboards → Șantiere în garanție*, șantier în garanție cu reținere. | Cardul și coloana *Rețineri de recuperat* arată suma. |

## Maparea la testele automate

Fișier: `tests/test_guarantee.py`, clasa `TestGuaranteeInPortfolio` (`post_install`, `-at_install`).

| Test | Scenariu |
|------|----------|
| `test_active_guarantee_on_site_account` | 1, 2 (o garanție activă și una închisă, fiecare cu sold 500 → `guarantee_balance` = 500) |

Soldul se scrie direct în baza de date în test, ca să nu depindă de configurarea contabilă a
tipului de garanție. Scenariile 3–5 sunt manuale.

Rulare:

```bash
odoo-bin -d <db> -i construction_site_dashboard_guarantee \
    --test-enable --test-tags=/construction_site_dashboard_guarantee --stop-after-init
```
