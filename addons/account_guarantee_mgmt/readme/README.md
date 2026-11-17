# Management Garanții (RO) - Odoo 19.0

**Versiune:** 19.0.1.0.2
**Status:** Productie
**Licenta:** OPL-1
**Mentinator:** Dakai Soft
**Repository:** https://github.com/dakai-soft/project-management

---

## 📚 Cuprins Documentatie

1. [GHID_UTILIZATOR.md](GHID_UTILIZATOR.md) — cum se constituie, se urmărește și se stinge o garanție
2. [GHID_PROCES.md](GHID_PROCES.md) — ciclul garanției, cine ce face, controale
3. [CONFORMITATE_LEGISLATIVA.md](CONFORMITATE_LEGISLATIVA.md) — garanția de bună execuție în legislație
4. [GHID_TESTARE.md](GHID_TESTARE.md) — scenarii manuale mapate la cele 3 teste
5. [GHID_DEVELOPER.md](GHID_DEVELOPER.md) — de ce soldul se decide după cont, nu după document
6. [DESCRIPTION.rst](DESCRIPTION.rst) — fragment OCA: descriere
7. [CONFIGURE.rst](CONFIGURE.rst) — fragment OCA: configurare

---

## 🎯 Scop Modul

**Pasul 9 din procesul suitei**, partea de garanție: ține evidența banilor
**reținuți din plăți** sau **depuși la furnizori**, până la eliberarea lor.

Modulul e generic — nu știe de șantiere. Legătura cu decontul de lucrări o face
`project_settlement_guarantee`.

Procesul întreg e în [`docs/README.md`](../../docs/README.md).

---

## ⌨️ Comenzi Rapide

```
Contabilitate → Garanții                         toate garanțiile
Garanție activă → „Stinge cu factură"            compensare cu o penalitate
Contabilitate → Configurare → Tipuri de Garanție setup: cont și direcție
```

Rularea testelor:

```
odoo -d <bd> -u account_guarantee_mgmt --test-enable \
     --test-tags /account_guarantee_mgmt --stop-after-init
```

---

## 🗂️ Structura Modul

```
account_guarantee_mgmt/
├── models/
│   ├── account_guarantee.py       garanția: cele patru cifre, stările
│   ├── account_guarantee_type.py  setup: cont, cont de despăgubire, DIRECȚIE
│   ├── account_move_line.py       guarantee_id pe linie — legătura cu contabilitatea
│   ├── account_payment.py         plata marcată ca fiind de garanție
│   ├── account_reconcile_model.py model de reconciliere „de garanție” (Tip garanție)
│   └── smart_contract.py          garanțiile contractului
├── wizard/guarantee_reconciliation.py  stingerea prin compensare
├── data/
│   ├── guarantee_product.xml      produsul de retenție, pentru liniile de factură
│   └── sequences.xml
├── report/guarantee_ledger_*       registrul de garanții
├── tests/test_guarantee_flow.py   3 teste
├── readme/
└── README.md
```

---

## ✅ Caracteristici

**Implementat**

- **Două direcții**: garanție **primită** de la client (datorie) și **depusă** la
  furnizor (creanță). Semnul soldului vine din direcție, nu din document
- **Patru cifre calculate**: reținut, restituit, despăgubiri, sold
- Soldul se decide **după contul din setup**, nu după tipul documentului — deci
  o reținere e văzută pe factură, pe storno sau pe notă manuală deopotrivă
- **Stingere prin compensare** cu o factură de reparație sau penalitate, printr-un
  wizard care nu lasă să se compenseze mai mult decât soldul
- Registru de garanții, ca raport
- Legătură cu contractul (`smart.contract`)

**NU include**

| Ce | Unde |
|---|---|
| reținerea automată din decontul de lucrări | `project_settlement_guarantee` |
| scrisorile de garanție bancară | — |

---

## 🔐 Cerinte Acces

Modulul folosește grupurile native de contabilitate. Garanțiile se văd de către
cine are acces la contabilitate; nu definește roluri proprii.

---

## 💻 Cerinte Sistem

| Cerinta | Valoare |
|---|---|
| Odoo | 19.0 |
| Module | `smart_contract`, `account_accountant`, `accountant` (Enterprise) |

---

## 📚 Cum Sa Folosesti Documentatia

| Public | Fisier |
|---|---|
| Contabil, financiar | [GHID_UTILIZATOR.md](GHID_UTILIZATOR.md) |
| Business, management | [GHID_PROCES.md](GHID_PROCES.md) |
| Audit | [CONFORMITATE_LEGISLATIVA.md](CONFORMITATE_LEGISLATIVA.md) |
| QA / tester | [GHID_TESTARE.md](GHID_TESTARE.md) |
| Dezvoltator | [GHID_DEVELOPER.md](GHID_DEVELOPER.md) |

---

**Versiune 19.0.1.0.2 | Licenta OPL-1 | Dakai Soft 2026**
