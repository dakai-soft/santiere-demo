# Ghid Developer — Management Garanții

## Pentru dezvoltatori

---

## 1. Modele

| Model | Rol | Moșteniri |
|---|---|---|
| `account.guarantee` | garanția, cu soldurile ei | `mail.thread`, `mail.activity.mixin` |
| `account.guarantee.type` | setup-ul: cont, cont de despăgubire, **direcție** | — |
| `account.move.line` | *extensie* — `guarantee_id` pe linie | — |
| `account.payment` | *extensie* — plata marcată ca fiind de garanție | — |
| `account.reconcile.model` | *extensie* — propuneri de reconciliere | — |
| `smart.contract` | *extensie* — garanțiile contractului | — |
| `guarantee.reconciliation.wizard` | stingerea prin compensare cu o factură | tranzient |

---

## 2. Decizia centrală: soldul se decide după **cont**, nu după tipul documentului

Asta e miezul modulului și e scris în cod:

```python
# CE INTRA IN SOLD: contul din setup-ul tipului de garantie, nu tipul
# documentului. O retinere poate ajunge pe o factura, pe un storno
# sau pe o nota manuala; ce decide apartenenta e contul.
account = rec.type_id.default_account_id
on_account = move_lines.filtered(lambda l: l.account_id == account)
```

**Ce era înainte și de ce nu mergea.** Filtrul se făcea pe
`move_type in ('in_invoice', 'out_invoice', 'in_refund', 'out_refund')` — deci
ignora tocmai cele două căi pe care modulul le implementează explicit:

1. **nota de compensare a wizardului**, care e `move_type='entry'`. Propria lui
   notă era **invizibilă pentru soldul pe care îl verifica**, deci compensarea
   nu putea funcționa niciodată;
2. **intrările manuale** pe contul garanției.

O **plată** (`account.payment`) rămâne pe drept în afara soldului:
`is_guarantee_payment` propagă `guarantee_id` pe liniile de bancă și de creanță,
care **nu** sunt contul garanției — deci tranzacția nu atinge contul implicat și
nu contribuie.

---

## 3. Semnul vine din **direcție**, nu din document

```python
sign = -1 if rec.type_id.guarantee_direction == 'inbound' else 1
```

| Direcție | Ce e contul pentru noi | O reținere… |
|---|---|---|
| **Primită** de la client (`inbound`) | **datorie** — banii nu sunt ai noștri | îl **creditează** (`balance` negativ în convenția Odoo) |
| **Depusă** la furnizor (`outbound`) | **creanță** — banii noștri, la el | îl **debitează** |

Totul e în oglindă între cele două. De aceea semnul se ia din setup, nu din
tipul documentului: aceeași notă contabilă înseamnă lucruri opuse pe cele două
direcții.

---

## 4. Cele patru cifre

| Câmp | Cum se calculează |
|---|---|
| `total_retained` | suma contribuțiilor **pozitive** de pe contul garanției |
| `total_released` | suma contribuțiilor **negative**, cu semn schimbat |
| `total_deducted` | contribuțiile de pe **contul de despăgubire**, cu semn invers |
| `balance` | suma tuturor contribuțiilor de pe contul garanției |
| `balance_company_curr` | același lucru, dar din `balance` brut — în moneda companiei |

Se numără **doar liniile postate** (`parent_state == 'posted'`). O notă în ciornă
nu mișcă soldul.

### Moneda: unde e exact și unde e informativ

```python
if line.currency_id == rec.currency_id:
    amount = line.amount_currency or line.balance
else:
    amount = line.balance          # fallback, moneda companiei
```

`amount_currency` e **0** pe o notă în moneda companiei — de aceea `or
line.balance`. Când garanția e în altă monedă decât linia, cifra din fallback e
**informativă**, nu exactă. Scris în cod ca atare.

### Fără tip de garanție, toate cifrele sunt zero

```python
if not rec.type_id:
    rec.total_retained = 0.0
    ...
    continue
```

Deliberat: fără setup nu se poate calcula, iar o excepție ar bloca
**recompute-ul în masă** al tuturor garanțiilor.

---

## 5. Wizardul de compensare

`guarantee.reconciliation.wizard` stinge o garanție contra unei facturi de
reparație sau penalitate.

1. propune suma: `min(factura.amount_residual, garantie.balance)`;
2. refuză dacă suma depășește soldul;
3. creează o notă `move_type='entry'` cu două linii: contul garanției pe o parte,
   contul de termen al facturii pe cealaltă, cu debitul și creditul **inversate
   după direcție**;
4. linia de pe contul garanției poartă `guarantee_id`, deci intră în sold.

> Punctul 4 e exact motivul pentru care filtrul pe `move_type` din §2 a trebuit
> schimbat: nota wizardului nu e o factură.

---

## 6. Ce nu funcționează încă

### Butonul de linii contabile e un ciot

```python
def action_view_ledger_lines(self):
    return True
```

E legat de un **stat button** din formular (`views/account_guarantee_views.xml`).
Utilizatorul îl vede, apasă, și nu se întâmplă nimic. Ar trebui să întoarcă o
acțiune de tip `ir.actions.act_window` pe `account.move.line`, cu domeniul
`[('guarantee_id', '=', self.id)]`.

### `action_activate` și `action_close` folosesc `update()`, nu `write()`

```python
def action_activate(self):
    return self.update({'state': 'active'})    # vs. action_forfeit, care scrie corect
```

`update()` merge pe o înregistrare reală, dar e metoda de **onchange**, nu cea
de scriere. Inconsecvent cu `action_forfeit`, care folosește `write`. Nu produce
un defect vizibil azi, dar e un tipar care surprinde la prima citire.

### Tranzițiile nu-și verifică starea de plecare

Butoanele sunt ascunse după stare în formular, dar metodele nu verifică nimic.
Un apel din cod sau dintr-o acțiune server poate duce o garanție închisă înapoi
în activă.

---

## 7. Puncte de extensie

| Vreau să… | Suprascriu |
|---|---|
| schimb ce intră în sold | `account.guarantee._compute_amounts()` — dar citește §2 întâi |
| adaug o direcție de garanție | `selection_add` pe `guarantee_direction` **și** ramura de semn din `_compute_amounts` |
| schimb nota de compensare | `guarantee.reconciliation.wizard.action_apply_reconciliation()` |
| leg garanția de alt document | `account.move.line.guarantee_id` e deja generic |
| schimb legarea garanției la reconcilierea bancară | `account.reconcile.model._trigger_reconciliation_model()` |

**Reconcilierea bancară cu un model** (`models/account_reconcile_model.py`):
un model e **de garanție** când are completat **Tip garanție**
(`account.reconcile.model.guarantee_type_id`). Doar un astfel de model caută
garanția partenerului de acel tip, cu suma tranzacției (`total_retained`), o leagă
de contrapartida de pe contul tipului și **impune** existența ei (fără garanție:
`UserError`, linia rămâne în suspensie). Orice alt model (comisioane, încasări
obișnuite) reconciliază ca în standard. Până la 19.0.1.0.3, verificarea rula pe
**orice** model și bloca toate reconcilierile partenerilor fără garanție.

---

## 8. Teste

`tests/test_guarantee_flow.py` — șapte scenarii:

| Test | Ce apără |
|---|---|
| `test_01_smr_retention_flow` | reținerea din factură crește soldul |
| `test_02_payment_guarantee_flow` | plata de garanție **nu** contribuie la sold |
| `test_03_wizard_reconciliation` | compensarea cu o factură scade soldul — testul care ar fi prins defectul din §2 |
| `test_ordinary_model_is_not_blocked` | model obișnuit, partener fără garanție: comisionul (−45) și încasarea (300) se reconciliază |
| `test_guarantee_model_requires_guarantee` | model de garanție, fără garanție de 300: refuzat, linia rămâne în suspensie |
| `test_guarantee_model_links_guarantee` | model de garanție, garanție de 300: contrapartida primește garanția |
| `test_guarantee_model_other_type_refused` | garanție de alt tip decât al modelului: refuzat |

Neacoperit: direcția `outbound` (oglinda), garanțiile în valută, tranzițiile de
stare.
