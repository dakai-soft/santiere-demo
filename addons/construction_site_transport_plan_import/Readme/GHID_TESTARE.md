# Ghid de testare — Import transport din fișierul de plan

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

### S2 — Import după numărul de înmatriculare
1. Creează în Parc auto un vehicul cu numărul `B 123 XYZ`.
2. Importă:
```
Fundatie
        Transport    B 123 XYZ    300    2.5
```
**Aștept:** o linie în *Transport* pe `Fundatie`, cu vehiculul corect, 300 km,
cost pe km 2.5.

### S3 — Import după nume
Scrie în fișier numele vehiculului în loc de număr.

**Aștept:** același rezultat.

### S4 — Vehicul inexistent
Scrie un număr care nu există.

**Aștept:** eroare care numește rândul și spune să scrii numărul de înmatriculare
sau să adaugi vehiculul. **Nimic** nu se scrie — nici liniile de pe alte rânduri
ale fișierului.

### S5 — Reimport
Importă același fișier de la S2 din nou.

**Aștept:** tot o singură linie; notificarea arată linia ca *actualizată*.

### S6 — Revizia kilometrilor
Schimbă 300 în 450 în fișier și reimportă.

**Aștept:** 450 km, nu 750.

### S7 — Coloanele în plus sunt ignorate
Adaugă o dată și o descriere după cost.

**Aștept:** importul reușește; kilometrii și costul intră, restul este ignorat.
Data planificată a liniei vine de la sarcină.

### S8 — Cost lăsat gol
Șterge costul din fișier și reimportă.

**Aștept:** kilometrii se actualizează, iar costul pe kilometru rămâne cel de
dinainte (o celulă goală nu este un cost de zero).

### S9 — Modul dezinstalat
Dezinstalează modulul și importă un fișier cu bloc `Transport`.

**Aștept:** eroare cu rândul, coloana și numele blocului; nimic nu se scrie.
