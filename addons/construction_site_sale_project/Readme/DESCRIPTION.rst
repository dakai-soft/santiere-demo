Transformă comanda de vânzare într-un șantier (proiect de construcție). Peste
mecanismul standard ``sale_project`` (proiecte și sarcini din liniile de
serviciu), modulul adaugă:

* bifa **Crează proiect de construcții** (``is_construction``) pe
  produsele-serviciu care creează proiect;
* denumirea șantierului (**Obiectiv**) pe comandă: la confirmare, o fereastră o
  cere, împreună cu managerul de proiect, dacă lipsește;
* proiectul creat din comandă primește numele obiectivului, devine șantier și
  primește depozitul comenzii; contul analitic poartă tot numele obiectivului;
* managerul de proiect este cel ales în fereastră sau, altfel, utilizatorul care
  confirmă comanda;
* liniile de materiale stocabile nu lansează livrări: devin resurse planificate pe
  sarcina secțiunii de care țin (sau pe *Products Task*);
* sarcina creată dintr-o linie de serviciu primește *Subtotal sarcină* egal cu
  subtotalul liniei și numele după descrierea liniei, comparată cu denumirea
  produsului **în limba clientului** (aceeași limbă în care Odoo a scris
  descrierea), oricare ar fi limba utilizatorului care confirmă.

Pentru crearea standard a proiectelor și sarcinilor din vânzare vezi
documentația Odoo `Sales and project
<https://www.odoo.com/documentation/19.0/applications/services/project.html>`_.
