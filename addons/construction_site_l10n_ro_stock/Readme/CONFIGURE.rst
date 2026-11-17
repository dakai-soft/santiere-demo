Modulul nu are setări proprii; se configurează prin modulele de care depinde.

* **Companie RO**: ``l10n_ro_stock`` creează operațiile de consum și de dare în
  folosință pe depozite. Pentru darea în folosință compania are nevoie de
  locația *Usage* (``l10n_ro_stock``) și de contul în afara bilanțului 8035
  (setat de planul de conturi RO, ``l10n_ro_config``).
* **Proiect de șantier**: categorie cu secvență și depozit de aprovizionare,
  apoi *Generează Depozit Șantier* (rolul *Construction Site Administrator*).
  Locația și operația de consum se completează automat.
* **Drepturi**: pentru operarea stocului ajunge *Inventar/Utilizator*
  (``stock.group_stock_user``). *Inventar/Administrator* rămâne necesar doar
  pentru ajustarea manuală a valorii și pentru costurile de achiziție (landed
  costs), ca în Odoo standard.
