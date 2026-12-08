# Ghid testare — Închiderea șantierului: cartea construcției

## Pentru QA

| Scenariu | Rezultat | Test |
|----------|----------|------|
| Șantier fără carte; cartea în generare; generată (4 pagini); un document scos după generare | Anomalie „never generated”; „being generated”; *Verificat* cu „4 pages”; anomalie „changed” | `tests/test_closing_book.py::test_closing_needs_the_book_generated` |
| Proiect cu un șablon PV: nr. PV lipsă, beneficiarul citit din client; apoi nr. PV completat | Anomalie „Documentele cărții completate” cu „Report no.” (fără beneficiar); apoi *Verificat*, „1 documents” | `tests/test_closing_book.py::test_closing_checks_the_documents_of_the_book_are_filled_in` |
