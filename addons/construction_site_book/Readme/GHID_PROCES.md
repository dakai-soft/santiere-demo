# Ghid proces — Cartea construcției

## Pentru management și BA

## 1. Descriere

Cartea construcției e documentul final al șantierului: toate documentele lui, într-un
PDF, cu OPIS. Odoo decide conținutul (managerul de șantier), serverul de conversie face
munca grea, asincron.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|-----|---------|------|
| Implementator / administrator | Configurează serverul, tipurile permise, regulile și capitolele | Setări, Reguli, Capitole |
| Echipa de șantier | Atașează documentele pe șantier, sarcini, recepții | Proiect, sarcini, recepții |
| Managerul de șantier | Verifică coerența: alege, ordonează, titluri; pornește generarea | *Cartea construcției* |
| Superiorii managerului | Primesc notificarea la final | Inbox / e-mail |
| Odoo ↔ serverul de conversie | Trimitere, conversie, asamblare, rezultat | În fundal (cron, callback) |

## 3. Fazele procesului

```
Reguli ─► Documente propuse ─► Managerul alege și ordonează ─► Generează
                                                                  │ (fundal)
   Trimitere fișier cu fișier ─► Conversie ─► OPIS cu paginile ─► Asamblare
                                                                  │
                         Notificare (inițiator + manager + superiori) ─► Descărcare
```

1. **Propunere**: regulile adaugă documentele noi (fără să schimbe alegerile făcute).
2. **Verificare**: managerul alege, ordonează, completează titlu/cod/dată.
3. **Generare** (fundal): fiecare fișier e trimis separat; serverul convertește și comunică
   numărul de pagini; Odoo face OPIS-ul; serverul asamblează și numerotează.
4. **Notificare** și **descărcare** (din Odoo sau din linkul serverului).
5. **Închiderea șantierului** verifică cartea: generată și nemodificată de atunci.

## 4. Când se aplică

Pe parcursul șantierului (generări intermediare) și obligatoriu înainte de închiderea lui.

## 5. Controale și guvernanță

- Doar managerul șantierului (sau un administrator de șantier) pornește generarea.
- O singură generare în curs pe carte; generarea lucrează pe o copie a listei de la pornire.
- Un document neconvertibil nu oprește cartea: apare *Neinclus* în OPIS, cu motivul.
- Callback-ul serverului e semnat (HMAC); fără semnătură corectă e refuzat. Starea se citește
  oricum de la server.
- Fiecare generare rămâne în istoric (cine, când, rezultat).

## 6. Ciclu recomandat

| Moment | Activitate |
|--------|------------|
| Pe parcursul lucrărilor | Atașați documentele pe sarcini și recepții |
| La fiecare etapă | *Găsește documente noi*; verificați lista |
| Înainte de recepție | Generați cartea; verificați OPIS-ul și documentele *Neincluse* |
| La închiderea șantierului | Verificarea *Cartea construcției* trebuie să fie în regulă |
