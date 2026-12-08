# Ghid developer — Cartea tehnică a construcției

## Pentru dezvoltatori
- Doar date (`data/construction_book_type_data.xml`, generat din lista pct. 7–10): tipurile
  `book_type_ctc` și `book_type_ctc_reduced`, capitolele, cerințele (`code`, `description` cu textul
  legal, `responsible`, `stage`, `mandatory`) și trei reguli cu `type_ids = CTC` și secvența 1–3,
  ca să fie înaintea regulilor generale (o linie per atașament: prima regulă câștigă).
- `post_init_hook`: companiile cu țara fiscală RO fără tip primesc CTC.
- Mecanismul (tipuri, cerințe, etape, închidere, indicativ) e în `construction_site_book` și
  `construction_site_book_closing`.
