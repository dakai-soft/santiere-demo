# Ghid testare — Șabloanele în cartea construcției

## Pentru QA

| Scenariu | Rezultat | Test |
|----------|----------|------|
| Șablon cu cheile beneficiar, nr_contract, diriginte; șantierul: beneficiar „Primaria X”, nr_contract „1/2026”; sarcina: nr_contract „12/2026”; rând OPIS „PV receptie fundatii”, PV-07; un document randat local înainte | Linie-șablon pe sarcină, titlu și cod din OPIS; documentul randat nu intră; lipsește „diriginte” → generarea pornește cu avertisment, „diriginte” trimis gol; după completare: pleacă șablonul, cu `{beneficiar: Primaria X, nr_contract: 12/2026, diriginte: Ing. Pop, prefix_document: PV, cod_document: PV-07, data_document: ""}`; doar el în `fill` | `tests/test_book_template.py::test_template_goes_with_its_keys` |
| Subsarcină cu „diriginte” propriu | nr_contract de la sarcina-părinte, beneficiar de la șantier | `test_subtask_inherits_the_keys_of_its_parent` |
