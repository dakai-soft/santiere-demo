# Ghid de testare — Import subcontractări din fișierul de plan

## 1. Teste automate

Modulul nu are teste proprii: nu adaugă câmpuri sau ecrane, doar o intrare în
registrul de blocuri al importului. Mecanismul de import este acoperit de
`construction_site_product_import/tests/`:

```bash
odoo -d <baza> -u construction_site_product_import \
     --test-enable --test-tags /construction_site_product_import --stop-after-init
```

Cu acest modul instalat, `test_a_block_no_module_plans_is_reported` se
auto-exclude, fiindcă blocul există acum.

## 2. Scenarii manuale

### S2 — Import cu produs existent
1. Creează un produs de tip serviciu `Foraj piloti`.
2. Importă:
```
Fundatie
        Subcontractari    Foraj piloti    2    45000
```
**Aștept:** o linie în *Subcontractări* pe `Fundatie`, cu produsul existent,
cantitate 2, cost unitar 45000. Notificarea arată `0` produse adăugate.

### S3 — Import cu denumire nouă
Importă o denumire care nu există în catalog.

**Aștept:** se creează un produs de **tip serviciu**, achiziționabil (verifică pe
formularul produsului); notificarea numără produsul adăugat.

### S4 — Reimport
Importă același fișier de la S2 din nou.

**Aștept:** tot o singură linie; notificarea arată linia ca *actualizată*.

### S5 — Revizia cantității
Schimbă 2 în 3 în fișier și reimportă.

**Aștept:** cantitatea devine 3, nu 5.

### S6 — Costul total, cu și fără *Editare prețuri*
1. Fără bifă: importă `1 | 45000`.
2. Cu bifă: reimportă.

**Aștept:** (1) costul total se calculează din costul unitar; (2) costul total
este scris din fișier (`-45000`).

### S7 — Coloanele în plus sunt ignorate
Adaugă o dată și o descriere după cost, pe rândul de subcontractare.

**Aștept:** importul reușește; cantitatea și costul intră, restul este ignorat.

### S8 — Blocul devine vizibil
Importă pe o sarcină nouă.

**Aștept:** bifa *Subcontractări* este pusă pe sarcină și liniile se văd.

### S9 — Modul dezinstalat
Dezinstalează modulul și importă un fișier cu bloc `Subcontractari`.

**Aștept:** eroare cu rândul, coloana și numele blocului; nimic nu se scrie.
