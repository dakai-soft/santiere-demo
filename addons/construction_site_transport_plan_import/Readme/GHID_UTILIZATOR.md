# Ghid utilizator — Import transport din fișierul de plan

## 1. Descriere

Acest modul adaugă blocul **`Transport`** în fișierul Excel de import al planului
de șantier. Nu are ecrane proprii: totul se întâmplă în același fișier și pe
același buton **Import** descris în
[ghidul modulului de import](../../construction_site_product_import/Readme/GHID_UTILIZATOR.md).

## 2. Configurare

Nimic de configurat. Modulul se instalează automat când ai și importul de plan și
modulul de transport.

Ce trebuie pregătit: **vehiculele în Parc auto**, cu numărul de înmatriculare.
Importul nu creează vehicule.

## 3. Pași de utilizare

În fișierul de plan, sub sarcina la care se referă, scrie cuvântul `Transport` și
apoi vehiculele:

```
      A            B             C              D      E
1     Fundatie
2                  Transport     B 123 XYZ      300    2.5
3                                Basculanta 16t 120    3.1
```

| Coloană | Conținut |
|---|---|
| C | numărul de înmatriculare **sau** numele vehiculului |
| D | **kilometri** planificați (nu ore) |
| E | cost planificat pe kilometru |

Trei coloane și nimic mai mult, ca orice bloc din fișier.

Cel mai sigur este să scrii **numărul de înmatriculare**: este unic, în timp ce
numele unui vehicul se poate repeta.

La reimportul aceluiași fișier liniile existente sunt actualizate după vehicul,
nu duplicate.

## 4. Depanare

| Mesaj | De ce apare | Ce faci |
|---|---|---|
| *Rândul N: '...' nu este un vehicul din parcul auto.* | Numele sau numărul nu se potrivește cu niciun vehicul. | Scrie numărul de înmatriculare exact, sau adaugă vehiculul în Parc auto. |
| *Rândul N, coloana B: această bază de date nu poate importa un bloc 'Transport' — modulul care îl planifică nu este instalat.* | Modulul acesta nu este instalat. | Instalează `construction_site_transport_plan_import` (sau modulul de transport, de care depinde). |
| Kilometrii planificați par prea mari sau prea mici | Coloana de cantitate este în **kilometri**; probabil ai completat ore. | Convertește în kilometri și reimportă — reimportul înlocuiește valoarea, nu o adună. |
| Costul pe kilometru nu este cel din fișa vehiculului | Coloana *Cost unitar* din fișier suprascrie `km_cost` pe linie. | Lasă coloana goală dacă vrei costul din fișa vehiculului. |
