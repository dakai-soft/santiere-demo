# Ghid testare — Șantier din comanda de vânzare

## Rulare teste automate

```bash
odoo-bin -d <db> --addons-path=<...> -i construction_site_sale_project \
    --test-tags=/construction_site_sale_project --stop-after-init
```

Testele sunt în `tests/test_task_name.py`, clasa `TestTaskName` (`post_install`, `-at_install`),
pe baza `SaleCommon` din Odoo.

## Date de test

- limba `ro_RO` activată;
- utilizatorul `sale_project_en`, limba `en_US`, *Vânzări: Administrator* + *Proiect:
  Administrator*;
- produsul *General Product*: serviciu, *Creează la comandă* = *Proiect și sarcină*, tradus în
  română *Produs general*;
- clienții *Client RO* (limba `ro_RO`) și *Client EN* (limba `en_US`);
- comanda: o linie cu produsul, preț `1.000`; sub descrierea calculată de Odoo (în limba
  clientului) se adaugă textul scenariului; comanda este confirmată de `sale_project_en`.

## Scenarii

| # | Scenariu | Pași | Rezultat așteptat | Test automat |
|---|----------|------|-------------------|--------------|
| 1 | Limba clientului diferă de a utilizatorului | Utilizator în engleză; *Client RO*; descriere `Tencuieli interioare`; **Confirmă** | Descrierea liniei `Produs general` + `Tencuieli interioare`; sarcina se numește `Tencuieli interioare` (nu `General Product`), fără descriere; *Subtotal sarcină* = subtotalul liniei (`1.000`) | `test_customer_language_differs_from_user` |
| 2 | Aceeași limbă | Utilizator în engleză; *Client EN*; descriere `Interior plastering`; **Confirmă** | Sarcina se numește `Interior plastering` | `test_same_language` |
| 3 | Descriere pe mai multe linii | Utilizator în engleză; *Client RO*; descriere `Tencuieli` + `Zugrăveli`; **Confirmă** | Sarcina se numește `Produs general` (denumirea produsului în limba clientului); descrierea sarcinii `Tencuieli` / `Zugrăveli`, fără denumirea produsului | `test_multiline_description_in_customer_language` |

Înainte de versiunea `19.0.0.0.3`, scenariile 1 și 3 dădeau sarcina *General Product*.

## Scenarii manuale fără test automat

Fluxul de confirmare cu fereastra *Set Construction Project Name*, proiectul-șantier, materialele
pe secțiuni și duplicarea comenzii sunt descrise în
[docs/05-scenarii-de-testare.md](../../docs/05-scenarii-de-testare.md), scenariile `TC-VNZ-01` …
`TC-VNZ-07`.
