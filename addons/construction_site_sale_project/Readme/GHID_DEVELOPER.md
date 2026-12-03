# Ghid developer — Șantier din comanda de vânzare

## Dependențe

| Modul | De ce |
|-------|-------|
| `construction_site` | `project.project.is_construction_site`, `supply_warehouse_id`, `pricelist_id`; obiectivul principal (`res.company.main_task_create`, `main_task_name`); `project.task.planned_revenue`, `task_product_ids` |
| `sale_project` | crearea proiectului și a sarcinilor din liniile de serviciu (`_timesheet_service_generation`, `_timesheet_create_project`, `_timesheet_create_task_prepare_values`), `service_tracking` |

`auto_install: True`: se instalează când ambele dependențe sunt instalate.

## Arhitectură

```
construction_site_sale_project/
├── model/
│   ├── sale.py                    # sale.order (obiectiv, confirmare), sale.order.line (proiect, sarcini, materiale)
│   ├── project.py                 # project.project: numele, șantierul și depozitul din obiectiv; lista de prețuri
│   ├── product.py                 # product.template.is_construction
│   ├── res_company.py             # _generate_construction_demo_data (date demo generate)
│   └── task.py                    # neîncărcat (import comentat în model/__init__.py)
├── wizard/sale_order_construction.py  # sale.order.construction.name
├── view/product_views.xml         # bifa is_construction lângă service_tracking
├── view/sale.xml                  # neîncărcat (comentat în manifest)
└── tests/test_task_name.py
```

## Modele și metode

| Model | Metodă / câmp | Ce face |
|-------|---------------|---------|
| `sale.order` | `obiectiv` (Char, `copy=False`) | numele șantierului |
| `sale.order` | `action_confirm` → `chackConstructionName` | deschide `sale.order.construction.name` dacă o linie are produs `is_construction` și comanda n-are obiectiv |
| `sale.order` | `_prepare_analytic_account_data` | contul analitic primește numele obiectivului |
| `sale.order` | `copy` | golește `project_id` și `contract_id` |
| `sale.order.line` | `_action_launch_stock_rule` | sare liniile comenzilor cu obiectiv |
| `sale.order.line` | `_timesheet_service_generation` | după `super()`: produsele stocabile devin `project.task.product` pe sarcina secțiunii precedente (sau *Products Task*); cumulează `planned_revenue` |
| `sale.order.line` | `_timesheet_create_project_prepare_values` | `user_id` = utilizatorul curent (nu pentru portal) |
| `sale.order.line` | `_timesheet_create_project` | cu `construction_project_managers` în context: creează proiectul ca PM-ul ales (`with_user(pm).sudo()`) |
| `sale.order.line` | `_timesheet_create_task_prepare_values` | `super()` în limba comenzii; `planned_revenue = price_subtotal` |
| `project.project` | `create` | din `sale_line_id` cu obiectiv: `name`, `is_construction_site`, `supply_warehouse_id` |
| `sale.order.construction.name` | `execute` | scrie obiectivul, confirmă cu `construction_project_managers = {order_id: user_id}` |

## Numele sarcinii și limba

`sale.order.line._compute_name` scrie descrierea liniei în limba comenzii
(`sale.order._get_lang()`: limba clientului, altfel limba contextului):
`<display_name produs>\n<descriere>`. `sale_project._timesheet_create_task_prepare_values` scoate
prima linie doar dacă este egală cu `product_id.display_name` **în limba contextului**. Fără
corecție, un utilizator `en_US` care confirmă comanda unui client `ro_RO` compară
`Produs general` cu `General Product`, deci sarcina primește numele produsului și descrierea
întreagă.

Override-ul apelează `super()` pe `self.with_context(lang=self.order_id._get_lang())`: comparația
și numele produsului din titlu (descriere pe mai multe linii) sunt în aceeași limbă cu descrierea.
Override-urile apelate prin acest `super()` (după ordinea de încărcare, de exemplu
`industry_fsm_sale`, `website_appointment_sale_project`) rulează și ele în limba comenzii: textele
traduse pe care le pun în sarcină (întrebările programării, în descriere) sunt în limba clientului.

Test: `tests/test_task_name.py` (vezi [GHID_TESTARE.md](GHID_TESTARE.md)).

## Puncte de extensie

- `_timesheet_create_task_prepare_values`: extindeți-l pentru alte valori ale sarcinii; contextul
  `lang` primit de `super()` este limba comenzii.
- `construction_project_managers` (context, `{sale.order id: res.users id}`): alt cod care confirmă
  comenzi poate alege managerul proiectului fără fereastră.
- `chackConstructionName(email=False)`: întoarce acțiunea ferestrei sau `False`.

## Versiuni

| Versiune | Schimbare |
|----------|-----------|
| 19.0.0.0.3 | Numele sarcinii create din linie se calculează în limba comenzii (clientului), nu în a utilizatorului; teste `TestTaskName`. |
