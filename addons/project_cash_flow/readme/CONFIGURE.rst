Pe proiect
----------

#. Tab **Setări**: bifați **Cash Flow Display**.
#. Verificați că proiectul are **cont analitic** (se creează singur dacă pontajele sunt active).

Categoria realizatului
----------------------

Completați **Categorie Cash Flow**:

* pe **conturile de cheltuieli** folosite (Contabilitate → Configurare → Plan de conturi),
  de exemplu: chirii → *Equipment*, servicii prestate de terți → *Subcontractors*,
  mărfuri și materiale → *Materials*, salarii → *Labor*;
* pe **categoriile de produse**, unde produsul trebuie să bată contul
  (Inventar → Configurare → Categorii de produse).

Liniile fără mapare intră la *Other*. Maparea se aplică și facturilor deja postate.

Plătitul
--------

Pentru ca o plată să stingă factura în Odoo 19, metodele de plată ale jurnalului de
bancă trebuie să aibă conturi de încasări/plăți în tranzit. Fără ele, plata rămâne
„în proces" și coloana **Paid** rămâne zero.
