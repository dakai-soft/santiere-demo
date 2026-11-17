Modulul funcționează imediat după instalare; nu are setări proprii.

* **Drepturi**: documentul *Închidere șantier*, meniul *Șantier → Închideri
  șantier* și butonul din proiect sunt disponibile grupului *Construction Site
  Administrator* (``construction_site.group_construction_manager``). Arhivarea
  proiectului la închidere nu cere drepturi de administrator de proiect.
* **Proiect**: butonul *Închide șantierul* apare pe proiectele marcate ca
  șantier (*Is Construction Site*); după închidere devine *Închidere șantier*
  (deschide documentul pentru consultare sau redeschidere).
* **Transferul materialelor rămase** cere ruta de retur creată de
  ``construction_site`` la generarea depozitului și o locație de tranzit.
* **Contabilitatea consumurilor** se compară cu notele contabile doar pentru
  produsele cu evaluare perpetuă și o locație de consum cu cont de evaluare (în
  localizarea română: ``construction_site_l10n_ro_stock``); la evaluarea
  periodică verificarea rămâne *De verificat* și se marchează manual.
* **Garanția**: pe închiderea *Cu garanție* completați *Garanție (luni)* (implicit 24);
  *Sfârșit garanție* se calculează la închidere.
* **Decontul** se verifică doar pe șantierele cu cel puțin un decont
  (*project.site.invoice*).
