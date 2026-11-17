# Ghid testare — Dashboard șantiere în garanție

## Scenarii manuale

| # | Scenariu | Pași | Rezultat așteptat |
|---|----------|------|-------------------|
| 1 | Șantier nou | Proiect *Construction Site* activ, fără închidere. | Portofoliu: *Stare șantier* = *În execuție*, risc calculat. |
| 2 | Închidere cu garanție | Închidere *Cu garanție*, 24 luni, închisă acum 30 de zile. | *În garanție*; data recepției = data închiderii; sfârșit garanție = data + 24 luni; zile rămase corecte; nivel risc gol. |
| 3 | Cost după recepție | Pontaj 10 h cu 40 de zile în urmă, 2 h cu 5 zile în urmă, cost orar 50. | *Cost după recepție* = 100 (doar pontajul de după recepție). |
| 4 | Expiră în curând | Închidere *Cu garanție* 24 luni, închisă acum 700 de zile. | *Garanție care expiră în 90 de zile* bifat; cardul arată „1 expiră în 90 de zile”. |
| 5 | Închidere definitivă | Închidere *Definitivă*, apoi închidere (arhivare). | *Închis*; șantierul nu apare în *Șantiere în garanție*, apare în *Șantiere închise*. |
| 6 | Etapa Garanție manual | Mutați un proiect fără închidere în etapa *Garanție*. | *În garanție*, fără dată de recepție. |
| 7 | Culori listă | Garanții cu 20 și 60 de zile rămase. | Primul rând roșu, al doilea chihlimbar. |
| 8 | Filtre | Filtrați după Client. | Cardurile, lista și graficele arată doar șantierele clientului. |
| 9 | Redeschidere | *Redeschide* pe o închidere *Cu garanție*. | Starea revine la *În execuție*. |

## Maparea la testele automate

Fișier: `tests/test_site_state.py`, clasa `TestSiteStateFromClosing` (`post_install`, `-at_install`).

| Test | Scenariu |
|------|----------|
| `test_warranty_closing` | 1, 2, 3 (stare execuție → garanție, dată recepție, sfârșit garanție, zile rămase, cost după recepție = 100, fără risc) |
| `test_warranty_expiring` | 4 |
| `test_definitive_closing` | 5 (stare *Închis* după `site_archived`) |

Scenariile 6–9 sunt manuale. Fișierul JSON al dashboard-ului e validat de Odoo la instalarea în
modul test (meniuri, modele, câmpuri).

Rulare:

```bash
odoo-bin -d <db> -i construction_site_dashboard_closing \
    --test-enable --test-tags=/construction_site_dashboard_closing --stop-after-init
```
