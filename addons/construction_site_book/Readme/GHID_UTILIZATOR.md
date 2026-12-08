# Ghid utilizator — Cartea construcției

## Pentru managerii de șantier

## 1. Descriere

Cartea construcției adună într-un singur PDF toate documentele șantierului: autorizații,
procese-verbale, certificate de calitate, situații, fotografii. Primele pagini sunt OPIS-ul
(cuprinsul), cu pagina de început și de sfârșit a fiecărui document.

Dumneavoastră decideți ce intră și în ce ordine. Generarea propriu-zisă o face un server de
conversie, în fundal: apăsați **Generează**, lucrați mai departe, iar când cartea e gata
primiți o notificare.

## 2. Configurare

Setările sunt în *Setări → Șantier → Cartea construcției* (administrator).

| Element | Ce face și de ce există |
|---------|-------------------------|
| **URL server de conversie** + **Conectare la server** | Completați adresa serverului și apăsați butonul. Odoo cere singur accesul: starea devine *În așteptarea aprobării*, iar după aprobarea Dakai devine *Conectat*, cu firma și licența la *Conectat ca*. Token-ul se primește automat; nu se introduce de mână. |
| **Notificări** | *Înregistrat*: serverul își anunță singur rezultatul către această bază Odoo (fără așteptare, fără reîncercări manuale). |
| **Stocarea cărții** | *În Odoo*: PDF-ul rămâne atașat cărții. *Pe serverul de conversie*: în Odoo rămâne linkul de descărcare (după spațiul cumpărat). Formatul: PDF simplu sau PDF/A. |
| **Șablon OPIS** | DOCX opțional pentru cuprins; gol: șablonul serverului. |
| **Tipuri de fișiere permise** | Doar acestea pot intra în carte (implicit: pdf, documente, foi de calcul, prezentări, imagini). Restul (de exemplu dwg) apar în listă, dar nu pot fi incluse. |
| **Tipul cărții** | Capitolele, regulile și documentele obligatorii; o localizare aduce tipul ei (în România, cartea tehnică a construcției). |
| **Șabloane de chei** | *Configurare → Șabloane de chei ale cărții construcției*: cheile (cod, etichetă, nivel proiect/obiectiv, sursa implicită, obligatorie), documentele DOCX care le folosesc și cerințele cărții pe care le furnizează. O localizare aduce șabloanele legii ei. |
| **Reguli și capitole** | Ce atașamente sunt propuse cărții (ale șantierului, ale obiectivelor, ale recepțiilor de materiale) și în ce capitol. |

Mesajele serverului (licența expiră, anunțuri) ajung la administratori în canalul de discuții *Server de conversie*.

![Șabloanele de chei](img/11_sabloane_chei.png)

![Un șablon: cheile, nivelul și sursa implicită](img/12_sablon_chei_pv.png)

![Conectarea: cererea așteaptă aprobarea](img/02_conectare_in_asteptare.png)

*Cererea a plecat; starea e „În așteptarea aprobării”.*

![Conectat: firma, licența și notificările înregistrate](img/03_conectat.png)

*După aprobare: „Conectat ca”, token-ul completat automat, notificările „Înregistrat”.*

## 3. Pași de utilizare

### 3.0 Cheile documentelor (pe proiect sau pe obiectiv)
Documentele tip (procese-verbale, fișe) au **chei** (`{{investitor}}`, `{{pv_nr}}`...) pe care serverul
de conversie le înlocuiește cu valori. Cheile vin din **șabloane de chei** (*Configurare → Șabloane de
chei ale cărții construcției*), nu din documentele încărcate.

1. Documentele șantierului (procesele-verbale de recepție, fișa de date sintetice) se aleg **pe proiect**,
   fila **Chei documente**; documentele unei lucrări anume, pe obiectivul ei (aceeași filă). Alegeți
   **Șabloane de chei**: documentele șablonului se atașează proiectului (sau obiectivului) și intră în carte la
   cerința lor; cheile apar în listă.
2. Fiecare cheie arată **Valoarea folosită** și **Sursa**: *Aici* (scrisă pe obiectiv), *Obiectiv principal*,
   *Proiect* (cheile comune ale proiectului), *Înregistrări* (citită din proiect, de ex. beneficiarul
   din clientul proiectului) sau *Lipsă*.
3. Scrieți o **Valoare proprie** doar unde valoarea implicită nu e bună. Cheile *Proiect (comună)* se
   completează o dată, pe proiect, pentru toate documentele; cheile *Document* sunt ale fiecărui
   document (pe proiect, coloana **Șablon** arată documentul: două PV-uri au fiecare numărul lui).
4. Cheile obligatorii fără valoare apar cu roșu și în **Chei lipsă**; la generare primiți un avertisment
   (documentul se generează, cu câmpul gol).
5. O cheie **listă** (de exemplu membrii comisiei) devine un tabel în document: scrieți câte un rând pe
   linie, cu coloanele separate prin `|` (de exemplu `ing. Vlad Rusu | Primăria Cluj-Napoca`).

![Cheile unui obiectiv: valoarea folosită și sursa ei](img/13_obiectiv_chei.png)

![Cheile documentelor proiectului: comune și ale fiecărui PV](img/14_proiect_chei.png)

### 3.1 Deschideți cartea
Pe șantier apăsați butonul **Cartea construcției**. Prima dată cartea se creează și își
caută singură documentele, după reguli.

### 3.2 Alegeți și ordonați documentele
În fila **Documente**:
- **În carte**: bifa decide dacă documentul intră. Documentele cu tip nepermis (aici planul dwg)
  nu pot fi bifate.
- Capitolele apar ca titluri în listă (de exemplu *Capitolul A*, *Capitolul B*), cu documentele
  lor dedesubt. Trageți de mânerul unui document pentru a-l muta: în același capitol schimbați
  ordinea, sub alt titlu îl mutați în acel capitol. Documentele fără capitol apar sub *Fără capitol*.
- Ordinea capitolelor e fixă (cea a tipului de carte); la server, cartea pleacă întâi pe capitole,
  apoi în ordinea dumneavoastră din fiecare capitol.
- Corectați **titlul**, **codul** și **data**: așa apar în OPIS. **Îndeplinește** leagă documentul
  de un document obligatoriu al tipului de carte.
- **Caută documente noi** adaugă ce s-a atașat între timp; alegerile deja făcute rămân.

![Cartea: capitolele ca titluri, cu documentele lor](img/04_carte_documente.png)

![După mutare: situația de lucrări prima în capitolul B, certificatul de urbanism mutat din A în B](img/04b_document_mutat.png)

### 3.3 Previzualizați un document
Butonul cu ochi (*Previzualizare (completată de server)*) cere serverului documentul așa cum va
intra în carte (un șablon, completat cu valorile cheilor). E tot în fundal: primiți un mesaj
când e gata, cu linkul **Deschide previzualizarea**. Previzualizarea nu e o generare a cărții.

![Mesajul „Previzualizarea … este gata”](img/05_previzualizare.png)

### 3.4 Generați
Apăsați **Generează cartea** și confirmați: documentele pleacă în fundal, puteți închide pagina.
Dacă lipsesc documente obligatorii, primiți un avertisment, dar generarea continuă.

![Confirmarea generării](img/06_generare_confirmare.png)

La final primiți (dumneavoastră și superiorii ierarhici ai managerului de șantier) un mesaj,
în Odoo și pe e-mail: *Cartea construcției este gata: N pagini*, cu linkul **Descarcă cartea**.

### 3.5 Rezultatul
- **Descarcă cartea** sau linkul din mesaj.
- Prima pagină e OPIS-ul: nr., denumire, cod, dată și paginile fiecărui document. Un document
  care nu a putut fi convertit (fișier corupt, PDF cu parolă) e marcat *neinclus*, cu motivul,
  în OPIS și pe rândul lui.
- PDF-ul are semne de carte (OPIS + câte unul pe document).
- Fila **Generări** păstrează istoricul; cu stocarea pe server, butonul de reîmprospătare cere
  un link de descărcare nou.
- Dacă schimbați documentele după generare, starea devine *Modificată ulterior*: generați din nou.

![Cartea generată: notificarea și istoricul](img/07_carte_generata.png)

![OPIS-ul](img/08_opis.png)

*OPIS-ul unei cărți cu 6 documente: declarația coruptă apare „neinclus”.*

![Paginile cărții](img/09_paginile_cartii.png)

*Toate cele 9 pagini: OPIS, PDF-uri, PV-ul DOCX, fotografia JPG și situația XLSX, într-un singur PDF.*

![Cartea păstrată pe serverul de conversie](img/10_carte_pe_server.png)

*Cu stocarea pe server: linkul de descărcare și butonul pentru un link nou.*

## 4. Depanare

| Mesaj / situație | De ce | Ce faceți |
|------------------|-------|-----------|
| „Only the site manager (…) starts the generation…” | Generarea o pornește doar managerul șantierului (sau un administrator de șantier) | Cereți-i managerului să genereze |
| „No document is included in the book.” | Nicio bifă *În carte* | Includeți cel puțin un document |
| „These documents cannot go into the book (file type)…” | Tip de fișier nepermis | Scoateți bifa sau înlocuiți fișierul (de exemplu cu un PDF) |
| „A generation of this book is already running.” | O generare e în curs | Așteptați notificarea sau anulați-o din fila *Generări* |
| „The conversion server … is not set” | Lipsește adresa serverului | Administratorul o completează în setări |
| Mesaj „The generation … failed: 401 …” | Token greșit pe server | Administratorul verifică token-ul |
| Document *Neinclus* | Serverul nu l-a putut converti | Deschideți fișierul, salvați-l ca PDF și atașați-l din nou |
