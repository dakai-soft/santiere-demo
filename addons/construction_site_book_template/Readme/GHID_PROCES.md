# Ghid proces — Șabloanele în cartea construcției

## Pentru management și BA

## 1. Descriere
Odoo gestionează cheile și valorile; serverul de conversie completează documentele.

## 2. Cine, ce face

| Rol | Ce face |
|-----|---------|
| Implementator | Încarcă șabloanele, extrage cheile |
| Echipa de șantier | Completează valorile pe șantier și pe sarcini |
| Managerul de șantier | Verifică cheile fără valoare în carte; generează |
| Serverul de conversie | Completează, convertește, pune în carte |

## 3. Fazele procesului
`Șablon (chei) ─► Valori (șantier → sarcină) ─► Verificare în carte ─► Generare: completare pe server`

## 4. Când se aplică
Pentru orice document din șablon care trebuie să ajungă în carte.

## 5. Controale și guvernanță
- Cheile fără valoare nu blochează: rămân goale în document, iar managerul e avertizat la pornire.
- O valoare goală nu înlocuiește una existentă de pe nivelul superior.

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| La deschiderea șantierului | Valorile comune pe șantier |
| La fiecare sarcină | Valorile proprii și rândul OPIS |
| Înainte de generare | Coloana *Keys Without Value* goală |
