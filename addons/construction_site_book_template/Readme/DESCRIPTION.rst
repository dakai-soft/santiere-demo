Șabloanele de documente ale sarcinilor (``construction_site_dynamic_template_renderer``)
intră în cartea construcției **ca șabloane**, cu valorile cheilor lor; serverul de
conversie le completează. Odoo nu mai randează nimic: butoanele *Render* și
*Generate constructor book* nu mai apar.

* **Cheile**: cele ale șablonului (``{{cheie}}``) plus cheile OPIS
  (``[[prefix_document]]``, ``[[cod_document]]``, ``[[data_document]]``).
* **Valorile**: ale șantierului, înlocuite de ale sarcinilor-părinte și, în final, de ale
  sarcinii (cea mai apropiată câștigă; o valoare goală nu înlocuiește).
* **Coerența**: cartea arată, pe fiecare șablon, cheile fără valoare. Generarea nu e blocată:
  managerul e avertizat, iar câmpurile rămân goale în document.
* **Previzualizarea** unui șablon completat, cerută serverului, înainte de carte.
* Titlul, codul și data din OPIS-ul sarcinii devin titlul, codul și data documentului din carte.
