# Ghid developer — Șabloanele în cartea construcției

## Pentru dezvoltatori
- `construction.book._collect_vals`: plus o linie pe fiecare `opis.parameter` cu
  `document_sablon_id` (atașamentul șablon, pe sarcină).
- `construction.book.line._fill_fields` → `project.task._book_template_fields(template)`: cheile
  șablonului (`document.template.parameter_ids`) cu valorile din `_book_key_values()` (șantier,
  apoi lanțul de sarcini de la rădăcină la sarcină), plus cheile OPIS.
- `_generation_warnings`: un avertisment pe fiecare șablon inclus cu `missing_keys` (fără blocare).
- `construction.book.rule._attachments`: exclude atașamentele `attachment_source = processed`.
- Vederile: ascund *Render* și *Generate constructor book* ale renderer-ului.
