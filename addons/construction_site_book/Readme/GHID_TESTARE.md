# Ghid testare — Cartea construcției

## Pentru QA și testeri

Teste automate: `tests/test_construction_book.py` (`TestConstructionBook`) și
`tests/test_callback.py` (`TestCallback`). Serverul de conversie e simulat (`tests/common.py`,
`FakeServer`).

| # | Scenariu | Rezultat așteptat | Test |
|---|----------|-------------------|------|
| 1 | Șantier cu un PDF pe proiect, un docx, un dwg și un jpg pe sarcină; deschideți cartea | 4 documente; docx pe sarcina lui; dwg *nu* poate fi inclus; a doua căutare adaugă doar documentul nou și păstrează alegerile | `test_collect_documents_by_rules` |
| 2 | Recepție de materiale cu certificat atașat | Propus doar după validarea recepției, pe sarcina mișcării, în capitolul *Recepții* | `test_reception_documents_go_on_their_task` |
| 3 | Alt utilizator apasă *Generează*; apoi managerul, de două ori | Refuzat; pornit; a doua oară refuzat (în curs) | `test_only_the_site_manager_generates` |
| 4 | Generare completă: PDF 2 pagini, docx 3 pagini, jpg neconvertibil; păstrare în Odoo | Trei fișiere trimise (fără OPIS: îl face serverul din rânduri); OPIS p. 1; PDF p. 2–3; docx p. 4–6; jpg *Neinclus* și „not included” în rândurile OPIS; dwg nu pleacă; PDF/A-2b; cartea atașată; ștearsă de pe server; mesaj la manager și șef; o modificare → *Modificată ulterior* | `test_full_generation_stored_in_odoo` |
| 5 | Șablon OPIS al firmei; apoi limita licenței de 2 documente | Șablonul pleacă `opis_tpl`, `template_file_id` în OPIS; a doua generare eșuează cu „accepts 2” | `test_company_opis_template_and_limits` |
| 6 | Păstrare pe server; link nou | Fără descărcare în Odoo; linkul serverului în mesaj; *Link nou* îl înlocuiește | `test_kept_on_the_server` |
| 7 | Server ocupat (503), apoi token greșit (401) | Reîncercare, apoi gata; 401: eșec notificat | `test_server_errors` |
| 8a | Previzualizarea unui document | Doar acel fișier trimis, fără asamblare și OPIS; PDF-ul pe rând; mesaj doar la solicitant; nu e o generare a cărții | `test_preview_of_one_document` |
| 8b | Webhook-ul serverului: semnătură greșită, mesaj vechi, licență, anunț | 401, 401, 204 (data licenței în setări), 204; mesajele în canalul *Server de conversie*, administratorul membru | `TestCallback.test_docgate_webhook` |
| 8c | Conectare: cerere aprobată ulterior; cod de activare; cerere refuzată | Cheia, secretul și licența salvate, starea *Conectat*, mesaj în canal, fără alte interogări; cu cod: imediat; refuz: starea *Refuzat* și motivul în canal | `tests/test_connection.py` |
| 8d | Capitolele ca titluri; fotografia obiectivului trasă deasupra autorizației (sub titlul șantierului); apoi capitolul *Execuție* tras sus cu documentele lui | Un titlu pe capitol; fotografia trece în capitolul șantierului, cartea devine *Modificată ulterior*; la server: fotografie, autorizație, PV (capitol, apoi ordinea managerului); titlurile revin în ordinea capitolelor, documentele rămân în capitolul lor || `test_chapters_are_headings_and_order_the_book` |
| 8e | Obiectiv cu șablonul PV (care include datele comune), apoi aplicat din nou | 4 chei pe obiectiv, cele 2 de proiect și pe proiect, documentul copiat o dată | `test_key_template.py::test_task_gets_the_keys_and_the_documents` |
| 8f | Beneficiarul din clientul proiectului, apoi suprascris pe proiect; sub-obiectiv; sursă greșită | *Înregistrări* → *Proiect*; sub-obiectivul primește nr. PV de la părinte (*Obiectiv principal*), apoi *Aici*; autorizația lipsă = 1 cheie lipsă; `partner.name` refuzat | `test_key_template.py::test_values_closest_wins` |
| 8g | Cartea cu documentul PV | La server: toate cheile obiectivului + `cod_document`; fișierul obișnuit pleacă fără chei; avertisment pentru cheia obligatorie lipsă | `test_key_template.py::test_book_sends_the_flattened_keys` |
| 8h | Cheia listă „membri”: 3 rânduri (o linie goală între ele, unul fără a doua coloană) | 3 rânduri `{nume, autoritate}`, celula lipsă goală; rândurile pleacă la server cu documentul | `test_key_template.py::test_list_keys_go_as_table_rows` |
| 8i | Proiect cu două șabloane PV (care includ aceleași chei comune) | Câte un nr. PV pe document, cheia comună o dată, 2 documente atașate proiectului și în carte, fiecare completat cu valorile lui; un obiectiv cu același șablon moștenește doar cheile comune | `test_key_template.py::test_templates_on_the_project` |
| 8 | Server neconfigurat | Generarea refuzată | `test_not_configured` |
| 9 | Callback cu semnătură greșită / corectă / lucrare inexistentă | 403 / 204 / 404 | `TestCallback.test_callback_signature` |

## Test manual cap-coadă (server real)

Rulat pe 29.11.2026 cu docgate 1.0.1.0.0 (Gotenberg 8.40) și firma demo „RO Company”; capturile
sunt în `GHID_UTILIZATOR.md` §2–§3.

| Pas | Acțiune | Rezultat așteptat |
|-----|---------|-------------------|
| 1 | *Setări → Șantier → Cartea construcției*: URL + **Conectare la server** | Starea *În așteptarea aprobării* |
| 2 | Cererea se aprobă la Dakai; la următoarea rulare a cron-ului | *Conectat*, „Conectat ca: firma, licența”, token completat, *Notificări: Înregistrat* |
| 3 | Șantier cu 7 atașamente: 2 PDF pe proiect; DOCX, DWG, JPG pe „Fundații”; XLSX și un PDF corupt pe „Structură”; deschideți cartea | 7 documente; DWG neinclus și nebifabil; capitolul și obiectivul completate |
| 4 | Previzualizare pe PV-ul DOCX | Mesaj „Previzualizarea … este gata” în câteva secunde, PDF de 4 pagini |
| 5 | **Generează cartea**, stocare *În Odoo* | Avertisment cu documentele obligatorii lipsă, apoi mesaj „Cartea construcției este gata: 9 pagini”; OPIS p. 1, PDF-urile p. 2 și 3, DOCX p. 4–7, JPG p. 8, XLSX p. 9; PDF-ul corupt *neinclus*; 6 semne de carte |
| 6 | Aceeași generare cu stocarea *Pe serverul de conversie* | Linkul serverului în mesaj și în *Generări*; descărcarea directă de pe link merge |
| 7 | **Închide șantierul** | „Cartea construcției”: *Verificat*; „Documentele obligatorii ale cărții”: *Anomalie* cu lista lipsurilor |
