# Ghid utilizator — Import subcontractări din fișierul de plan

## 1. Descriere

Acest modul adaugă blocul **`Subcontractari`** în fișierul Excel de import al
planului de șantier. Nu are ecrane proprii: totul se întâmplă în același fișier
și pe același buton **Import** descris în
[ghidul modulului de import](../../construction_site_product_import/Readme/GHID_UTILIZATOR.md).

## 2. Configurare

Nimic de configurat. Modulul se instalează automat când ai și importul de plan și
modulul de subcontractări.

Singura decizie care te privește este bifa **Editare prețuri** de pe proiect:
nebifată, costul total al liniei se calculează din costul unitar importat;
bifată, este scris direct din fișier.

## 3. Pași de utilizare

În fișierul de plan, sub sarcina la care se referă, scrie cuvântul
`Subcontractari` și apoi lucrările:

```
      A            B                  C                D      E
1     Fundatie
2                  Subcontractari     Foraj piloti     1      45000
3                                     Injectii ciment  120    85
```

| Coloană | Conținut |
|---|---|
| C | denumirea lucrării subcontractate (nume sau referință internă de produs) |
| D | cantitatea planificată |
| E | costul unitar planificat |

Trei coloane și nimic mai mult, ca orice bloc din fișier.

Dacă denumirea nu există în catalog, se creează un **produs de tip serviciu**,
achiziționabil. Notificarea de la finalul importului îți spune câte produse au
fost adăugate.

La reimportul aceluiași fișier liniile existente sunt actualizate după produs,
nu duplicate.

## 4. Depanare

| Mesaj | De ce apare | Ce faci |
|---|---|---|
| *Rândul N, coloana B: această bază de date nu poate importa un bloc 'Subcontractari' — modulul care îl planifică nu este instalat.* | Modulul acesta nu este instalat. | Instalează `construction_site_subcontracting_plan_import` (sau modulul de subcontractări, de care depinde). |
| *Rândul N: '...' nu există în catalog.* (doar în wizard-ul de import produse) | Wizard-ul nu creează produse. | Adaugă lucrarea ca produs de tip serviciu, apoi reimportă. |
| Costul unitar apare rotunjit | `planned_cost_unit` este un câmp întreg, prin proiectarea modulului de subcontractări. | Pentru sume cu zecimale, bifează *Editare prețuri* pe proiect: atunci se scrie și costul total, exact. |
