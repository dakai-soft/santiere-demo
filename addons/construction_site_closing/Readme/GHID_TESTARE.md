# Ghid testare — Închidere șantier

## Pentru QA și echipa de implementare

## Rulare teste automate

```bash
odoo-bin -d <db> --addons-path=<...> -i construction_site_closing \
    --test-enable --test-tags=/construction_site_closing --stop-after-init
```

Testele sunt în `tests/test_site_closing.py`, clasa `TestSiteClosing` (`post_install`,
`-at_install`). Corecțiile de stoc din `construction_site` folosite de închidere au testele lor în
`construction_site/tests/test_site_stock_flow.py` (`--test-tags=/construction_site:TestSiteStockFlow`).

> `construction_site` citește `project.task.planned_date_begin` (câmp din `project_enterprise`):
> testele rulează pe o bază cu Enterprise sau cu un modul care definește câmpul.

## Date de test

- depozit de aprovizionare *Supply* (`SUPP`) și o locație de tranzit (creată dacă lipsește);
- proiect-șantier *Site*: categorie cu secvență, client *Site Client*, locație de consum *Site
  Consume* (producție, în afara depozitului), tip de consum *Site Consume*, cont analitic *Site
  Analytic*; depozitul generat cu `createLogistic()`;
- produs stocabil *Site Material*, cost standard `5`, evaluare periodică (implicit în Odoo 19);
- sarcina *Task* cu materialul *Site Material*, planificat `10`.

Valorile sunt în moneda companiei de test (formatul mesajelor: `1,000.00`).

## Scenarii

| # | Scenariu | Pași | Rezultat așteptat | Test automat |
|---|----------|------|-------------------|--------------|
| 1 | Șantier gol, ciclul complet | *Închide șantierul* din proiect; din nou din proiect; *Închide șantierul* pe document în starea *Nou*; *Validează*; *Închide șantierul*; *Redeschide* | 10 verificări, toate *Verificat*; a doua deschidere dă același document; închiderea din *Nou* refuzată; *Verificat*; apoi depozit, locația-părinte și rutele depozitului arhivate, locația de consum (în afara depozitului) **activă**, proiect, sarcină și cont analitic arhivate, nota „Construction site closed” în chatter-ul proiectului; după redeschidere *Nou*, proiect, sarcină, depozit și cont analitic active | `test_empty_site_closes` |
| 2 | Consum, verificare contabilă la evaluare periodică | Recepție `10` buc. în stocul șantierului; deschidere; *Validează*; *Arhivează depozitul*; *Consumă materialele rămase*; încă un consum și un transfer; validarea transferului; *Reîmprospătează*; *Validează*; *Marchează verificat* pe verificarea contabilă; reîmprospătare; *Validează* | Stoc rămas, materiale de consumat și valoare stoc (`50`) în *Anomalie*; validarea și arhivarea depozitului refuzate. După consum: un transfer spre locația de consum, `10` buc.; *Fără operațiuni în curs* în *Anomalie*, butonul deschide transferul (`stock.picking`); al doilea consum și transferul refuzate, mesajul listează transferul, butonul îl deschide (`stock.picking`). După validare: stoc, materiale, valoare în regulă; *Consumuri înregistrate în contabilitate* *De verificat* cu `50` în mesaj; validarea refuzată; după marcare rămâne *Verificat* la reîmprospătare, aprobatorul = utilizatorul; validarea reușește | `test_consume_remaining_materials` |
| 3 | Marcare manuală și revenire | Recepție `2` buc.; *Marchează verificat* pe stocul rămas; ↻; marcarea tuturor; *Validează*; marcare pe document validat; *Resetează* | *Verificat*, rezultat manual, notă cu numele verificării în chatter; după ↻ din nou *Anomalie*, fără aprobator; marcarea pe document validat refuzată; după resetare *Nou*, marcarea manuală păstrată | `test_manual_result_reset` |
| 4 | Transfer o singură dată pe produs | A doua linie de sarcină cu același produs; recepție `4` buc.; *Transferă materialele rămase*; validare; reîmprospătare | Transfer spre stocul *Supply* de `4` buc. (nu `8`); stoc rămas în regulă | `test_return_remaining_materials` |
| 5 | Nimic de consumat/returnat | Șantier gol; *Consumă…*, *Transferă…* | Erorile „Nu mai există materiale recepționate de consumat.” și „Nu există materiale rămase de returnat.” | `test_nothing_to_consume_or_return` |
| 6 | Locație de consum comună | Transfer nevalidat din depozitul *Supply* spre locația de consum a șantierului | *Fără operațiuni în curs* rămâne *Verificat* (transferul nu atinge depozitul șantierului) | `test_shared_consume_location` |
| 7 | Proiect fără companie | Proiect fără cont analitic și fără companie | Închiderea are compania curentă; valoarea stocului în regulă | `test_project_without_company` |
| 8 | Administrator de șantier fără drept de administrator de proiect | Utilizator *Construction Site Administrator* + *Proiect: Utilizator* + *Inventar: Utilizator* (fără *Inventar: Administrator*), urmăritor al proiectului: deschide, validează, închide, redeschide | Fără eroare de acces; proiect și depozit arhivate; *Închis de* = utilizatorul; după redeschidere proiectul activ | `test_construction_manager_closes_site` |
| 9 | Vânzare legată prin contul analitic | Comandă `1 × 1.000` (serviciu, facturare pe comandă) cu linia pe contul analitic al proiectului; factură ciornă; postare | Înainte: *Comenzi de vânzare facturate* *Anomalie*, `1,000.00` în mesaj, butonul deschide comanda; cu factura ciornă: ambele verificări de vânzare *Anomalie*; după postare: ambele *Verificat* | `test_sale_left_to_invoice` |
| 10 | Decont | Fără decont; apoi un decont (`project.site.invoice`) pe proiect și sarcina cu valoare `1.000` | Fără decont: verificarea *Decont facturat* lipsește; cu decont: *Anomalie*, `1,000.00` în mesaj, butonul deschide sarcina | `test_settlement_left_to_invoice` |
| 11 | Achiziție: recepție, factură fără cont analitic, postare | Comandă `3 × 5` cu proiectul pe linie; recepție; factură ciornă fără distribuție analitică; postare | *Achiziții recepționate* *Anomalie*, apoi în regulă; *Achiziții facturate* *Anomalie* după recepție, în regulă după factură; *Fără facturi furnizor ciornă* *Anomalie* (factura găsită prin linia de achiziție), în regulă după postare | `test_purchase_received_and_billed` |
| 12 | Serviciu facturat pe cantitatea recepționată | Comandă de serviciu (*On received quantities*) confirmată, nerecepționată | *Achiziții recepționate* *Anomalie* | `test_service_purchase_not_received` |
| 13 | Vânzare în altă monedă | Curs `0,2`; comandă `1 × 100` în moneda străină | Mesajul *Comenzi de vânzare facturate* conține `500.00` (moneda companiei) | `test_sale_in_foreign_currency` |
| 14 | Administrator de șantier fără drepturi de vânzări | Utilizator *Construction Site Administrator* + *Proiect: Utilizator* + *Inventar: Utilizator*, fără vânzări; comandă confirmată pe contul analitic al proiectului; *Închide șantierul* | Documentul se deschide; *Comenzi de vânzare facturate* în *Anomalie* | `test_manager_without_sales_rights_sees_sales` |
| 15 | Consum fără valoare, evaluare perpetuă | Produs cu cost `0`; recepție și consum `10` buc.; deschidere | *Consumuri înregistrate în contabilitate* *Verificat* (mutarea fără valoare nu are notă) | `test_zero_value_consumption_needs_no_entry` |
| 16 | Închidere cu garanție, apoi definitivă | *Tipul închiderii* = *Cu garanție*; *Validează*; *Închide șantierul*; *Garanție (luni)* = 36; *Închide definitiv*; din nou *Închide definitiv*; *Redeschide* | După închidere: proiectul în etapa *Garanție*, proiect și depozit active, banda *Închis, șantier păstrat*; *Sfârșit garanție* = data închiderii + 24 luni (implicit), apoi + 36 luni după modificare. După *Închide definitiv*: arhivate; a doua oară: eroare. După redeschidere: active, etapa inițială | `test_warranty_closing_keeps_site` |

## Verificări manuale suplimentare

| # | Verificare | Rezultat așteptat |
|---|------------|-------------------|
| M1 | Utilizator fără *Construction Site Administrator* | Nu vede butonul din proiect, nici meniul *Închideri șantier* |
| M2 | Limba *Română* | Formularul, verificările, mesajele, erorile și notele din chatter sunt în română |
| M3 | Lista verificărilor | Etichete colorate (verde/roșu/albastru); 🔍 doar pe verificările cu documente; *Marchează verificat* doar în *Nou*; ↻ doar pe verificările marcate manual |
| M4 | Proiect închis | Butonul devine *Închidere șantier*; *Return of materials* ascuns |
| M5 | Localizare RO (`construction_site_l10n_ro_stock`) | Locația și tipul de consum (în depozit) se arhivează odată cu depozitul; consumurile au notă contabilă, verificarea contabilă *Verificat* fără marcare |
| M6 | Recepție de la furnizor nevalidată în depozitul șantierului | *Fără operațiuni în curs* *Anomalie*; arhivarea depozitului refuzată |
| M7 | Redeschidere | Proiectul, sarcinile (toate), depozitul și contul analitic arhivat de închidere sunt din nou active |
| M8 | Câmpurile de garanție | *Garanție (luni)* vizibil doar la tipul *Cu garanție*; needitabil după *Închide definitiv*; *Sfârșit garanție* afișat pe formular după închidere și în coloana opțională din listă; gol la închiderea *Definitivă* |
