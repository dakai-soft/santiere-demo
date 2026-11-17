Leagă depozitul de șantier generat de ``construction_site`` de localizarea
română a stocului (``l10n_ro_stock``, ``l10n_ro_stock_account``).

* **Locația de consum RO**: la *Generează Depozit Șantier* se creează locația
  ``<Depozit> - Consume`` (tip *Producție*), legată de depozit
  (``l10n_ro_wh_consume_loc_id``). Ruta ``<Depozit>: Consume`` folosește
  operația de consum RO a depozitului (``l10n_ro_consume_type_id``).
* **Proiectul** preia locația și operația de consum din depozit (câmpuri
  calculate); în formularul proiectului nu se mai completează manual.
* **Ieșiri de stoc RO fără Inventar/Administrator**: bonul de consum, livrarea,
  returul la furnizor, transferul și consumul automat la custodie (FIFO pe
  locație), precum și darea în folosință, se validează cu
  *Inventar/Utilizator*, ca în Odoo standard. Ajustarea manuală a valorii
  rămâne la *Inventar/Administrator*.

Contabilitatea RO (conturi, monografii, OMFP 1802/2014) este în
``l10n_ro_stock_account``; modulul nu o modifică.
