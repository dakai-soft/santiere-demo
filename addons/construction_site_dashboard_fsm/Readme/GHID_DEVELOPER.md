# Ghid developer — construction_site_dashboard_fsm

## Model `construction.site.intervention.report`
Raport SQL (`_auto = False`, `_table_query`), moștenește `construction.site.state.mixin`.

Rânduri: `project_task t JOIN project_project p ON p.id = t.project_id`, cu
`p.is_construction_site AND p.is_fsm AND closing.closed_date IS NOT NULL
AND t.create_date::date >= closing.closed_date` (aliasul `closing` vine din `_site_closing_join()`).

| Câmp | Sursă |
|------|-------|
| `date` | `planned_date_begin`, altfel `date_deadline`, altfel `create_date` |
| `under_warranty`, `billing` | bifa nativă `under_warranty` (`warranty` / `billable`) |
| `task_state` | `1_done` → done, `1_canceled` → canceled, altfel open |
| `hours` | `effective_hours` |
| `cost` | `SUM(-amount)` din `account_analytic_line` cu `task_id` |
| `revenue` | `SUM(-balance)` din liniile de venit ale facturilor de client postate cu `task_id` |
| `margin` | `revenue - cost` |
| `site_state` | `_site_state_sql()` |

Costul în garanție al șantierului nu se calculează aici: pontajele intervențiilor sunt pe contul
analitic al șantierului și intră în `warranty_cost` al portofoliului (`after_reception`).

## Dashboard
`data/files/interventions_dashboard.json`, generat de
`construction_site_dashboard/tools/gen_dashboards.py` (`build_interventions`).
