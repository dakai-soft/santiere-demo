Închiderea unui șantier (proiect de construcții) pe modelul închiderii de
perioadă din Odoo (*account.return*): un document **Închidere șantier** per
proiect, cu **verificări** calculate din date, **revizuite** una câte una, o
**validare** când toate trec și, la final, **închiderea** propriu-zisă.

* **Stări**: *Nou* (verificările se reîmprospătează, se pot rula acțiunile pe
  stoc) → *Verificat* (verificările sunt înghețate) → *Închis*. *Resetează* și
  *Redeschide* întorc documentul la *Nou*.
* **Tipul închiderii**: *Definitivă* (depozit, proiect, sarcini și, opțional,
  cont analitic arhivate) sau *Cu garanție* (proiectul în etapa *Garanție*,
  proiectul și depozitul active; la final, *Închide definitiv*). La garanție:
  *Garanție (luni)* (implicit 24, editabil până la arhivare) și *Sfârșit garanție*
  (data închiderii + lunile de garanție). Alte tipuri se
  adaugă prin ``_close_site`` / ``_reopen_site``.
* **Verificări** pe trei secțiuni, fiecare cu rezultat *De verificat*,
  *Verificat* sau *Anomalie*, un mesaj cu cifrele și un buton care deschide
  documentele în cauză:

  * *Stoc șantier*: stoc rămas în depozit, operațiuni nevalidate, materiale
    recepționate și neconsumate;
  * *Contabilitate stoc*: valoarea stocului rămas, consumurile înregistrate
    contabil (la evaluarea periodică: valoarea consumată, de verificat manual);
  * *Facturare*: comenzi de vânzare facturate, decont facturat (șantierele
    facturate prin decont), facturi client ciornă, achiziții recepționate și
    facturate, facturi furnizor ciornă.

* **Revizuire manuală**: o verificare poate fi marcată *Verificat* de
  utilizator (aprobatorul se reține, schimbarea se notează în chatter);
  reîmprospătarea nu o mai schimbă până la *Înapoi la rezultatul automat*.
* **Acțiuni pe stoc** (în starea *Nou*): consumul materialelor rămase,
  transferul lor în depozitul de aprovizionare, arhivarea depozitului cu
  locațiile, tipurile de operațiuni, rutele și regulile lui.

* **Vânzări blocate**: pe un șantier în etapa *Garanție*, închis sau arhivat nu se
  mai adaugă comenzi de vânzare (proiect, cont analitic pe linie sau produs cu
  sarcini în șantier), nici la salvare, nici la confirmare. Comenzile existente se
  facturează în continuare. Facturile de furnizor pe șantier se postează, dar
  cheltuielile nu se mai refacturează clientului (notă pe factură).

Nimic nu se șterge: documentele de stoc, comenzile, facturile și notele
contabile rămân; închiderea se poate redeschide.

Consumul și transferul folosesc mecanismele din ``construction_site``
(consumul pe sarcini și *Return of materials*).
