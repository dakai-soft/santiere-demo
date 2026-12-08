# Ghid utilizator — Șabloanele în cartea construcției

## Pentru managerii de șantier

## 1. Descriere
Documentele făcute din șabloane (procese-verbale, declarații) nu se mai generează în Odoo.
Intră în carte ca șabloane, cu valorile cheilor, iar serverul de conversie le completează
la generarea cărții.

## 2. Configurare

| Element | Unde | Ce face |
|---------|------|---------|
| Șablonul și cheile lui | *Șantier → Configurare → Document Templates* | Fișierul DOCX cu `{{cheie}}`; cheile se extrag din el |
| Valorile cheilor pe șantier | Șantier → fila *Parameters* | Valori comune tuturor documentelor șantierului |
| Valorile pe sarcină | Sarcină → fila *OPIS* → *Template parameters* | Înlocuiesc valorile șantierului pentru documentele sarcinii (și ale subsarcinilor) |
| Rândul OPIS | Sarcină → *OPIS parameters* | Denumirea, codul, data documentului în carte |

## 3. Pași de utilizare
1. Pe sarcină alegeți șabloanele; completați denumirea, codul, data în *OPIS parameters*.
2. Completați valorile cheilor pe șantier și, unde diferă, pe sarcină.
3. În carte (*Găsește documente noi*) șabloanele apar cu bifa *Template*; coloana *Keys Without
   Value* arată ce lipsește.
4. Opțional, previzualizați șablonul completat (butonul cu ochi).
5. Generați cartea: serverul completează și convertește șabloanele. Cheile fără valoare rămân
   goale, iar mesajul de pornire le enumeră.

## 4. Depanare

| Mesaj | De ce | Ce faceți |
|-------|-------|-----------|
| Mesajul „Warning, left empty in the documents…” la pornirea generării | Un șablon inclus are chei goale: rămân goale în document | Completați valorile pe șantier sau pe sarcină și generați din nou, dacă e nevoie |
| Coloana *Missing Keys* după generare | Serverul a găsit în document chei necunoscute Odoo | Adăugați cheia în parametrii șablonului (*Extract keys*) și valoarea ei |
