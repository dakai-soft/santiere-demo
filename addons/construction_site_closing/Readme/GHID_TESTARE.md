# Ghid testare — Închidere șantier

## Pentru QA și echipa de implementare

## Rulare teste automate

```bash
odoo-bin -d <db> --addons-path=<...> -i construction_site_closing \
    --test-enable --test-tags=/construction_site_closing --stop-after-init
```

Testele sunt în `tests/test_site_closing.py`, clasa `TestSiteClosing`, și în
`tests/test_sale_lock.py`, clasa `TestSiteSalesLock` (vânzările blocate), ambele `post_install`,
`-at_install`. Corecțiile de stoc din `construction_site` folosite de închidere au testele lor în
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
| 16b | Numele închiderii urmează proiectul | Proiectul redenumit (de ex. cod nou: `[NEW/001] …`) | Numele închiderii conține noul nume | `test_closing_name_follows_the_project` |
| 17 | Vânzări pe șantier deschis | Comandă pe proiectul șantierului, cu linia pe contul analitic; confirmare | Confirmată | `TestSiteSalesLock.test_01_open_site_sells` |
| 18 | Etapa *Garanție* blochează | Proiectul în etapa *Garanție*; comandă cu *Proiect* = șantierul | *Vânzări blocate* bifat; salvarea refuzată | `TestSiteSalesLock.test_02_warranty_stage_locks` |
| 19 | Analiticul liniei | Șantier în garanție; comandă fără proiect cu linia pe contul șantierului; apoi o comandă fără analitic căreia i se pune contul | Ambele refuzate | `TestSiteSalesLock.test_03_analytic_line_locks` |
| 20 | Produs cu sarcini în șantier | Serviciu *Creează o sarcină într-un proiect existent* = șantierul; șantier în garanție; comandă cu produsul | Refuzată | `TestSiteSalesLock.test_04_product_creating_tasks_in_the_site_locks` |
| 21 | Ciornă dinainte | Ciornă pe șantier; șantierul trece în garanție; *Confirmă* | Refuzată; rămâne ciornă | `TestSiteSalesLock.test_05_draft_before_closing_is_not_confirmed` |
| 22 | Închis, redeschis, arhivat | Închidere *Definitivă* în starea *Închis*; *Nou*; arhivarea proiectului | Blocat; deblocat; blocat | `TestSiteSalesLock.test_06_closed_or_archived_site_locks` |
| 23 | Alt șantier | Șantierul A în garanție; comandă pe șantierul B | Confirmată | `TestSiteSalesLock.test_07_other_projects_unaffected` |
| 24 | Cont analitic comun | Șantierul B pe același cont ca A; A în garanție; comandă pe cont | Confirmată | `TestSiteSalesLock.test_08_shared_analytic_account_does_not_lock` |
| 25 | Câmpul *Proiect* | Șantier în garanție; lista proiectelor din comandă | Șantierul lipsește; celălalt apare | `TestSiteSalesLock.test_09_project_field_hides_locked_sites` |
| 26 | Comenzi existente | Comandă confirmată; șantierul în garanție; linie de avans; linie nouă; linie de refacturare (`is_expense`) | Avansul trece; linia nouă și linia de refacturare refuzate | `TestSiteSalesLock.test_10_existing_orders_keep_invoicing` |
| 27 | Refacturarea cheltuielilor | Comandă confirmată pe șantier; produs *Refacturare: La cost*; factură de furnizor `1 × 50` pe contul șantierului, postată; șantierul în garanție; a doua factură identică | Prima: o linie de refacturare pe comandă. A doua: factura *Postată*, linia analitică pe contul șantierului fără linie de vânzare, comanda tot cu o singură linie de refacturare, nota *„… nu s-a refacturat pe S0…”* pe factură | `TestSiteSalesLock.test_11_expense_not_reinvoiced_on_locked_site` |
| 28 | Șantier deschis, comandă cu o linie pe șantierul blocat | Comandă pe șantierul B (deschis) cu o linie pe contul șantierului A; confirmare; A în garanție; factură de furnizor `1 × 50` pe contul lui B | Factura *Postată*; comanda primește o linie de refacturare | `TestSiteSalesLock.test_12_open_site_bill_posts_despite_a_line_on_a_locked_site` |
| 29 | Factură refacturată, apoi resetată | Comandă pe șantier; factură de furnizor `1 × 50` postată (linie de refacturare, livrat `1`); șantierul în garanție; *Resetează în ciornă*; *Postează* | Aceeași linie de refacturare, livrat `1`; nicio linie nouă; fără nota „nu s-a refacturat”; linia facturii arată *Refacturat pe* = linia comenzii | `TestSiteSalesLock.test_13_reposted_bill_keeps_its_reinvoice` |
| 30 | Factură nouă după garanție, cu o linie de refacturare rămasă fără cost | Șantier deschis: factură `1 × 50` postată, resetată și postată din nou (Odoo lasă linia veche cu livrat `0` și creează una nouă); șantierul în garanție; factură nouă identică | Liniile comenzii rămân la livrat `0` și `1`; factura nouă are nota „nu s-a refacturat” | `TestSiteSalesLock.test_14_new_bill_does_not_take_an_orphan_reinvoice` |
| 31 | Cantitate mărită după garanție | Factură `1 × 50` refacturată; șantierul în garanție; *Resetează în ciornă*; cantitatea `2`; *Postează* | Livratul liniei de refacturare nu trece de `1`; nota „nu s-a refacturat” | `TestSiteSalesLock.test_15_more_quantity_after_lock_is_not_reinvoiced` |
| 32 | Linie de refacturare copiată | Ciornă pe șantierul B cu o linie de refacturare pe contul șantierului A; A în garanție; *Confirmă* | Refuzată | `TestSiteSalesLock.test_16_copied_reinvoice_line_is_not_confirmed` |
| 33 | Altă unitate după garanție | Produs cu ambalajul *Pachet 6*; factură `1 buc. × 50` refacturată; șantierul în garanție; *Resetează în ciornă*; unitatea *Pachet 6*; *Postează* | Livratul liniei de refacturare nu trece de `1`; nota „nu s-a refacturat” | `TestSiteSalesLock.test_17_other_unit_after_lock_is_not_reinvoiced` |
| 34 | Refacturare retrasă înainte de garanție | Factură refacturată; *Anulează* cât șantierul e deschis; șantierul în garanție; *Resetează în ciornă*; *Postează* | Linia facturii fără *Refacturat pe* după anulare; livratul rămâne `0`; nota „nu s-a refacturat” | `TestSiteSalesLock.test_18_reinvoice_withdrawn_before_lock_does_not_come_back` |
| 35 | Comandă fără proiect | Comandă confirmată fără *Proiect*, cu linia pe contul șantierului; șantierul în garanție; linie de refacturare nouă | Refuzată | `TestSiteSalesLock.test_19_order_without_project_takes_no_reinvoice` |
| 36 | Comandă fără proiect, cost pe șantierul ei deschis | Comandă fără *Proiect* cu o linie pe șantierul B (deschis) și una pe A; A în garanție; linie de refacturare pe contul lui B; apoi una fără analitic | Prima trece; a doua refuzată | `TestSiteSalesLock.test_20_order_without_project_reinvoices_its_open_site` |
| 37 | Comandă fără proiect, cont comun care nu e de proiect | Comandă fără *Proiect* cu linia pe `șantier,departament`; șantierul în garanție; linie de refacturare pe contul departamentului | Refuzată | `TestSiteSalesLock.test_21_order_without_project_shared_non_site_account` |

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
| M9 | Cheltuială de angajat refacturată (`sale_expense` instalat; fără test automat, modulul nu e în baza de test) | Cheltuială cu *Client de refacturat* = comanda șantierului, postată cât șantierul e deschis; șantierul în garanție; *Resetează în ciornă* și *Postează* nota contabilă | Aceeași linie de refacturare, cu cheltuiala legată; pe o comandă neblocată și cantitatea comandată refăcută; nota contabilă se postează și cu comanda blocată |
