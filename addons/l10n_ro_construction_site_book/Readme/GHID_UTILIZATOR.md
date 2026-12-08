# Ghid utilizator — Cartea tehnică a construcției

## Pentru managerii de șantier și responsabilii cu cartea tehnică

## 1. Descriere
Cartea construcției unui șantier din România este **Cartea tehnică a construcției**:
centralizatorul, capitolele A–D și lista documentelor cerute de `HG 273/1994`, anexa nr. 6.
Fila **Documente obligatorii** a cărții arată ce lipsește, cine îl furnizează și la ce recepție.

## 2. Configurare

| Element | Unde | Ce face |
|---------|------|---------|
| Tipul cărții | Setări → Cartea construcției → *Book Type* | CTC (implicit pentru companiile din România) sau forma redusă (pct. 11) |
| Documentele obligatorii | *Construction Book Types* → CTC | Lista din anexa nr. 6, cu responsabil și etapă; implementatorul o poate adapta |

## 3. Pași de utilizare
1. Documentele încărcate pe șantier intră în capitolul A, cele de pe obiective în B, certificatele
   și procesele-verbale de la recepțiile de materiale în B (pct. 8 lit. b).
2. Pe fiecare document alegeți, în coloana **Îndeplinește**, cerința pe care o îndeplinește (de
   exemplu autorizația de construire → A.b, PV de faze determinante → B.c).
3. Fila **Documente obligatorii**: roșu = lipsește un document obligatoriu; coloana *Etapă* spune
   când trebuie să existe (la recepția la terminarea lucrărilor, la recepția finală, în exploatare).
4. Generați cartea: OPIS-ul arată indicativul fiecărui document (A1, A2, B1…).
5. La închiderea șantierului cu garanție (recepția la terminarea lucrărilor) se cer documentele
   etapei *La terminarea lucrărilor*; la închiderea definitivă (recepția finală), și cele *La recepția finală*.

![Documentele obligatorii ale cărții tehnice](img/01_documente_obligatorii.png)

*Fila „Documente obligatorii”: ce e furnizat, ce lipsește, cine răspunde (HG 273/1994, anexa nr. 6) și etapa.*

### 3.1 Documentele tip ale legii (șabloane de chei)
Modulul aduce, gata de folosit, modelele din HG 273/1994 ca documente DOCX cu chei:

| Șablon | Model legal | Cerința din carte | Nivel |
|--------|-------------|-------------------|-------|
| Date comune ale investiției | antetul anexelor nr. 1, 2, 4 și pct. 1–6, 11 din anexa nr. 6 | — (inclus de celelalte) | proiect |
| PV de recepție parțială | anexa nr. 1 | — | obiectiv |
| PV de recepție la terminarea lucrărilor | anexa nr. 2 | C.a | obiectiv |
| PV de suspendare a recepției la terminarea lucrărilor | anexa nr. 3 | C.b | obiectiv |
| PV de recepție finală | anexa nr. 4 | C.a | obiectiv |
| PV de suspendare a recepției finale | anexa nr. 5 | C.b | obiectiv |
| Fișa de date sintetice | anexa nr. 6 | F (centralizator) | proiect |

1. Pe proiect, fila **Chei documente**, alegeți șabloanele: fișa de date sintetice și PV-urile de recepție,
   pe rând, când vine recepția. Documentele se atașează proiectului și intră în carte la cerința lor
   (fișa în centralizator, PV-urile în capitolul C).
2. Completați o dată datele investiției (cheile comune): adresa, cartea funciară, autorizația de construire,
   dirigintele de șantier. Beneficiarul (clientul proiectului), executantul (compania), șeful de șantier
   (managerul proiectului) și data începerii se citesc singure.
3. Completați datele fiecărui PV (coloana **Șablon** arată documentul): numărul, data, comisia, decizia.
   Membrii comisiei și participanții sunt tabele: câte un rând pe linie, `nume | autoritatea` (respectiv
   `nume | calitatea`).
4. La generare, serverul de conversie completează documentul cu valorile, în PDF.
5. La închiderea șantierului, verificarea **Documentele cărții completate** arată ce chei obligatorii
   lipsesc din PV-uri și din fișă.

![Cartea: fișa de date sintetice în centralizator, PV-ul de recepție la capitolul C](img/02_carte_cu_pv.png)

![PV de recepție la terminarea lucrărilor, completat de server](img/03_pv_receptie_completat.png)

![Semnăturile comisiei, din același tabel](img/05_pv_receptie_semnaturi.png)

![Fișa de date sintetice, completată](img/04_fisa_date_sintetice.png)

## 4. Depanare

| Situație | De ce | Ce faceți |
|----------|-------|-----------|
| Verificarea „Documentele obligatorii ale cărții” e anomalie | Un document obligatoriu al etapei lipsește | Încărcați-l și legați-l de cerință (*Îndeplinește*), sau acceptați verificarea dacă nu se aplică lucrării |
| Un document apare în alt capitol decât trebuie | Regula l-a propus după locul unde a fost încărcat | Schimbați capitolul pe rândul documentului |
| Pentru o casă P+1 lista e prea lungă | Tipul CTC complet | Alegeți forma redusă pe carte (pct. 11) |
