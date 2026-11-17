Modul-punte: adaugă blocul ``Subcontractari`` la fișierul de import outline din
``construction_site_product_import``, ca lucrările subcontractate să se poată
planifica pe sarcini din același fișier Excel ca materialele, manopera și
utilajele::

    Fundatie
                 Subcontractari    Foraj piloti    1    45000

Coloanele blocului sunt cantitatea planificată și costul unitar planificat --
trei coloane cu tot cu denumirea -- care ajung în
``project.task.subcontracting`` (``planned_qty``, ``planned_cost_unit``). O denumire care nu se găsește în catalog oprește importul: nimic nu
se creează, iar potrivirea ignoră majusculele și diacriticele.

Modulul nu are interfață proprie: se instalează automat când sunt prezente atât
importul de plan, cât și modulul de subcontractări.
