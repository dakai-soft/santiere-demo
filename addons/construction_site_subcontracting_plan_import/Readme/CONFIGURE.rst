Nu are nicio configurare proprie. Se instalează automat (``auto_install``) când
sunt instalate ``construction_site_product_import`` și
``construction_site_subcontracting``.

De verificat:

#. **Produsele de subcontractare.** Importul creează automat un produs de tip
   serviciu pentru o denumire nouă. Dacă vrei să folosești produse deja definite,
   scrie în fișier numele exact sau referința internă a produsului.

#. **Costul planificat.** Costul unitar din fișier se scrie în
   ``planned_cost_unit``, din care linia calculează costul total. Pe un proiect
   cu *Editare prețuri* bifat se scrie și ``planned_cost``, pentru că acolo
   calculul stă deoparte ca să nu șteargă o valoare introdusă manual.

#. **Blocul are două coloane.** Cantitatea planificată și costul unitar
   planificat, ca orice bloc din fișier. O celulă de cost goală nu este un cost
   de zero: lasă costul stocat neatins.
