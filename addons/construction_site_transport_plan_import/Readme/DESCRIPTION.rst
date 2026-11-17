Modul-punte: adaugă blocul ``Transport`` la fișierul de import outline din
``construction_site_product_import``, ca transportul să se poată planifica pe
sarcini din același fișier Excel ca materialele, manopera și utilajele::

    Fundatie
                 Transport         B 123 XYZ       300    2.5

Transportul se planifică în **kilometri**: coloana de cantitate ține kilometrii
planificați, iar coloana de cost ține costul unui kilometru. Trei coloane cu tot
cu vehiculul, ca orice bloc din fișier. Valorile ajung în
``project.task.transport`` (``planned_kms``, ``km_cost``).

Vehiculul se caută în parcul auto după **număr de înmatriculare** sau după nume,
fără să conteze majusculele și diacriticele. Nu este creat automat: un vehicul
inventat ar planifica un cost pe kilometru de zero.

Modulul nu are interfață proprie: se instalează automat când sunt prezente atât
importul de plan, cât și modulul de transport.
