# Ghid testare — Cartea tehnică a construcției

## Pentru QA

| # | Scenariu | Rezultat așteptat | Test |
|---|----------|-------------------|------|
| 1 | Tipul CTC | Capitole: centralizator, A, B, C, D; 24 de cerințe (fișa sintetică + pct. 7 a–g, 8 a–f, 9 a–b, 10 a–h); A.b la terminare, C.a la recepția finală, D.c în exploatare; B.d opțional; forma redusă cu 4 cerințe | `tests/test_ctc.py::test_structure_of_annex_6` |
| 2 | Carte pe un șantier RO | Tipul CTC; documentul șantierului în A, al sarcinii în B; legat de A.b → *provided*; OPIS cu indicativele A1, B1, B2 | `test_book_of_a_romanian_site` |
| 3 | Închiderea cu garanție / definitivă | Doar cerințele *La terminarea lucrărilor* / și cele *La recepția finală* | `construction_site_book_closing/tests/test_closing_book.py::test_closing_lists_missing_required_documents` |

## Șabloanele de chei (documentele legii)

| # | Scenariu | Rezultat așteptat | Test |
|---|----------|-------------------|------|
| K1 | Documentele anexelor nr. 1–5 și fișa de date sintetice | 6 documente; fiecare `{{cheie}}` din ele există în șablonul lor (cu datele comune incluse) | `tests/test_key_templates_ro.py::test_every_key_of_the_documents_is_in_its_template` |
| K2 | Sursele cheilor pe un proiect | Toate căile există; beneficiarul = clientul proiectului; executantul = compania | `tests/test_key_templates_ro.py::test_sources_read_the_project` |
| K3 | Manual: obiectiv „Recepție la terminarea lucrărilor” cu șablonul PV, datele comune pe proiect, generare | PV-ul în capitolul C (C.a), completat în PDF cu valorile proiectului și ale obiectivului; membrii comisiei și participanții ca tabele | — (capturile din `GHID_UTILIZATOR.md` §3.1) |
