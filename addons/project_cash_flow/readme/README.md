# Cash Flow pe Proiect (RO) - Odoo 19.0

**Versiune:** 19.0.1.2.0
**Licenta:** OPL-1
**Mentinator:** Dakai Soft
**Repository:** https://github.com/dakai-soft/project-management

---

## 📚 Cuprins Documentatie

1. [GHID_UTILIZATOR.md](GHID_UTILIZATOR.md) — planificarea, citirea raportului, maparea categoriilor
2. [GHID_PROCES.md](GHID_PROCES.md) — cine planifică, cine înregistrează realizatul, ciclul lunar
3. [GHID_TESTARE.md](GHID_TESTARE.md) — scenarii manuale mapate la testele automate
4. [GHID_DEVELOPER.md](GHID_DEVELOPER.md) — view-ul SQL, de unde vine fiecare coloană, puncte de extensie
5. [CONFORMITATE_LEGISLATIVA.md](CONFORMITATE_LEGISLATIVA.md) — raport de gestiune, fără document fiscal
6. [DESCRIPTION.rst](DESCRIPTION.rst) — fragment OCA: descriere
7. [CONFIGURE.rst](CONFIGURE.rst) — fragment OCA: configurare

---

## 🎯 Scop Modul

Încasările și plățile unui proiect, în trei coloane așezate una lângă alta: **planificat**
(liniile de buget și etapele), **facturat** (registrul analitic al proiectului) și **plătit**
(partea stinsă din facturi, calculată de `project_cost_report`). Fiecare rând arată
documentul din care vine cifra, iar realizatul are o categorie reală: manoperă, materiale,
echipamente, subcontractori sau altele.

---

## ⌨️ Comenzi Rapide

```
Proiect → Raportare → Cash Flow                     pivot, grafic, listă
Proiect → tab „Cash Flow Planning"                  liniile de buget planificate
Contabilitate → Plan de conturi → cont              „Categorie Cash Flow"
Inventar → Configurare → Categorii de produse       „Categorie Cash Flow"
```

Rularea testelor:

```
odoo -d <bd> -u project_cash_flow --test-enable \
     --test-tags /project_cash_flow --stop-after-init
```

---

## 🗂️ Structura Modul

```
project_cash_flow/
├── models/
│   ├── project_budget_line.py   linia de buget planificată + selecția de categorii
│   ├── project_milestone.py     etapa creează singură linia de încasare
│   ├── project_project.py       totaluri pe proiect, „facturat" stocat, cron
│   ├── account_move_line.py     categoria de cash flow a liniei de factură
│   ├── account_account.py       maparea pe cont
│   └── product_category.py      maparea pe categoria de produs
├── report/cash_flow_report.py   view SQL: planificat ∪ realizat, cu documentul
├── views/                       proiect, sarcină, etapă, cont, categorie, factură
├── data/ir_cron_data.xml        recalcularea zilnică a facturatului pe proiect
└── tests/                       categorie, monedă, documente
```

---

## ✅ Caracteristici

**Implementat**

- Planificare pe linii de buget (proiect, sarcină, etapă), cu cinci categorii
- Linie de încasare creată automat din etapă, din linia de vânzare
- Realizat din registrul analitic, în moneda proiectului
- Documentul fiecărui rând: tip, număr, partener, sarcină, angajat, cu deschidere directă
- Categoria realizatului de pe linia facturii: document → produs → cont, corectabilă

**NU include, deliberat**

- Datarea plății la data încasării — plătitul stă pe rândul facturii (vezi GHID_DEVELOPER)
- Prognoza automată a plăților din termenele de plată

---

## 🔐 Cerinte Acces

Liniile de buget: utilizator și manager de proiect. Raportul: doar citire. Deschiderea unei
facturi din raport cere drepturile contabile obișnuite.

---

## 🖥️ Cerinte Sistem

| | |
|---|---|
| Odoo | 19.0 |
| Module necesare | `project`, `sale_project`, `hr_timesheet`, `account` |

---

**Versiune 19.0.1.2.0 | Licenta OPL-1 | Dakai Soft 2026**
