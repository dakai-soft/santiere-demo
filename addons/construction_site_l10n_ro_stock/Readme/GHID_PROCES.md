# Ghid proces — Construction Site l10n RO Stock

## Pentru management, BA și audit intern

## 1. Descriere

Modulul pregătește depozitul de șantier pentru gestiunea românească (locație și rută de
consum) și permite gestionarilor să opereze stocul șantierului cu dreptul
*Inventar/Utilizator*, fără drepturi de administrator. Procesul de șantier propriu-zis
(deviz, aprovizionare, consum pe sarcini) este descris în `construction_site`.

## 2. Cine, ce face

| Rol | Ce face | Unde |
|---|---|---|
| Construction Site Administrator | generează depozitul de șantier (cu locația și ruta de consum) | proiect → *Generează Depozit Șantier* |
| Gestionar / șef de șantier (*Inventar/Utilizator*) | recepții, bonuri de consum, dare în folosință, transferuri, retururi | *Inventar* |
| Administrator stoc (*Inventar/Administrator*) | ajustări manuale de valoare, costuri de achiziție (landed costs) | *Inventar* (evaluare, landed costs) |
| Contabil | verifică notele contabile generate automat | *Contabilitate* |

## 3. Fazele procesului

1. **Generare depozit**: depozitul de șantier, locația `<Depozit> - Consume`, ruta de consum.
2. **Aprovizionare**: recepții în depozitul de șantier (`construction_site`, `purchase_stock`).
3. **Consum / dare în folosință**: gestionarul validează bonul; valoarea se calculează
   automat (FIFO pe locație sau cost mediu) și se înregistrează nota contabilă.
4. **Corecții de valoare** (excepție): doar administratorul de stoc.
5. **Închidere șantier**: `construction_site_closing`.

```
 Generare depozit ──► Recepții ──► Consum / dare în folosință ──► Închidere șantier
 (administrator       (gestionar)   (gestionar: valoare și notă      (construction_site_closing)
  șantier)                           contabilă automate)
                                          │
                                          └─► corecție manuală de valoare (administrator stoc)
```

## 4. Când se aplică

Pe proiectele marcate ca șantier, în companii cu localizare română (`l10n_ro_stock`
instalat, companie RO). Pentru celelalte companii, `construction_site` cere locația și
tipul de consum completate manual pe proiect.

## 5. Controale și guvernanță

- **Segregarea sarcinilor**: gestionarul validează documentul de stoc; valoarea și nota
  contabilă se calculează de sistem, nu le introduce el. Ajustarea manuală a valorii
  (`product.value`) rămâne la *Inventar/Administrator*, ca în Odoo standard.
- **Trasabilitate**: valorile și notele contabile au ca autor utilizatorul care a
  validat (`create_uid`, `user_id` pe `product.value`), nu superutilizatorul.
- **Fără drepturi noi pe produse**: modulul nu dă drept de scriere pe produse sau pe
  valoare (fără ACL nou pe `product.template`, `product.product`, `product.value`).
- **Punte temporară**: scrierea internă a valorii cu drepturi ridicate se elimină după
  corectura din OCA `l10n_ro_stock_account` (vezi `GHID_DEVELOPER.md`).

## 6. Ciclu recomandat

| Moment | Activitate |
|---|---|
| Deschidere șantier | generare depozit; verificare locație și rută de consum |
| Zilnic / la livrare | recepții și bonuri de consum de către gestionar |
| La predarea echipamentelor | dare în folosință |
| Lunar | contabilul verifică notele de consum și de dare în folosință |
| La nevoie | corecții de valoare de către administratorul de stoc |
| Final șantier | închidere (`construction_site_closing`) |
