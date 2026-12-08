# Ghid utilizator — Închiderea șantierului: cartea construcției

## Pentru managerii de șantier

## 1. Descriere
La închiderea șantierului apare verificarea **Cartea construcției**: șantierul se închide
cu cartea generată, cu documentele de acum.

## 2. Configurare
Fără setări proprii. Cartea se configurează în `construction_site_book`.

## 3. Pași de utilizare
1. Deschideți închiderea șantierului: verificarea *Cartea construcției* arată starea cărții.
2. Dacă e anomalie, butonul ei deschide cartea: generați-o (sau din nou).
3. După notificare, reîmprospătați verificările: devine *Verificat*.
4. **Documentele cărții completate**: documentele tip ale cărții (procesele-verbale de recepție, fișa de
   date sintetice) au toate cheile obligatorii completate. Dacă nu, mesajul arată documentul și cheile lipsă:
   completați-le pe proiect (fila **Chei documente**) și generați cartea din nou.

![Închiderea șantierului: verificările cărții](img/01_inchidere_santier.png)

*„Cartea construcției”: verificat (cartea e generată). „Documentele obligatorii ale cărții”: anomalie, cu lista documentelor lipsă; se poate marca verificat. „Documentele cărții completate”: verificat.*

![Decizia comisiei lipsă din PV: anomalie](img/02_inchidere_chei_lipsa.png)

*Înainte de completarea deciziei: „PV recepție la terminarea lucrărilor: Decizia comisiei”.*

## 4. Depanare

| Mesaj | De ce | Ce faceți |
|-------|-------|-----------|
| „…never generated…” | Cartea nu a fost generată | Generați cartea |
| „…being generated…” | Generarea e în curs | Așteptați notificarea, apoi reîmprospătați |
| „…changed after its last generation…” | Documentele s-au schimbat | Generați din nou |
| „…failed…” | Ultima generare a eșuat | Vedeți motivul în carte, corectați, generați din nou |
