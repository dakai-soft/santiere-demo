# Ghid developer — Rețineri de garanție în dashboard-uri

## Arhitectură

Modul-punte: `depends = construction_site_dashboard, account_guarantee_mgmt`, `auto_install = True`.
Fără câmpuri, vederi sau date proprii.

| Componentă | Fișier | Rol |
|------------|--------|-----|
| `construction.site.portfolio.report` (extensie) | `models/construction_site_portfolio_report.py` | Suprascrie `_guarantee_join()`. |

## `_guarantee_join()`

Hook definit în `construction_site_dashboard` (implicit un `LEFT JOIN` gol cu aliasul
`guarantee`). Aici:

```sql
LEFT JOIN (
    SELECT gp.id AS project_id,
           SUM(g.balance_company_curr) AS balance,
           MIN(g.expiration_date)      AS expiration
    FROM account_guarantee g
    JOIN project_project gp ON gp.account_id = g.analytic_account_id
    WHERE g.state = 'active'
    GROUP BY gp.id
) guarantee ON guarantee.project_id = p.id
```

| Câmp portofoliu | Sursă |
|-----------------|-------|
| `guarantee_balance` („Rețineri de recuperat”) | `COALESCE(guarantee.balance, 0)` |
| `guarantee_expiration` („Expirare reținere”) | `guarantee.expiration` |

Note:

- legătura e **contul analitic**: `account_guarantee.analytic_account_id = project_project.account_id`;
  un cont folosit de mai multe proiecte dă aceeași sumă pe fiecare;
- `balance_company_curr` e stocat (calculat din liniile contabile postate pe contul tipului de
  garanție, cu semnul dat de direcție);
- garanțiile nu au `_depends` în raport: `construction.site.state.mixin._table_sql` face
  `flush_all()` înainte de interogare.

## Puncte de extensie

| Punct | Pentru |
|-------|--------|
| `_guarantee_join()` | altă legătură (de exemplu prin contract sau partener), filtrare pe direcție/tip; păstrați aliasul `guarantee` și coloanele `project_id`, `balance`, `expiration` |
