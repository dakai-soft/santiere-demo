Modulul nu cere nicio configurare la instalare. De verificat, înainte de primul
import:

#. **Proiectul este marcat ca șantier.** Câmpul *Importă planul din fișier XLS*
   și butonul *Import* apar doar pe proiectele cu *Is Construction Site*
   bifat.

#. **Costul materialelor: pe sarcină sau din produs.** Bifa *Editare prețuri*
   (``task_edit_price``) de pe proiect decide dacă costul unitar al unui
   material se poate scrie **de mână** pe formularul sarcinii. Importul nu
   depinde de ea: o valoare scrisă în coloana *Cost unitar* se impune în ambele
   cazuri, iar o celulă goală sau ``0`` lasă linia pe prețul din sistem.

#. **Modulele de plan pentru celelalte resurse.** Fiecare tip de resursă vine cu
   modulul lui:

   ============================================== =========================
   Bloc în fișier                                 Modul
   ============================================== =========================
   ``Produse`` / ``Materiale``                    (acest modul)
   ``Angajati`` / ``Manopera``                    construction_site_employee_plan_import
   ``Utilaje`` / ``Echipamente``                  construction_site_equipment_plan_import
   ``Subcontractari``                             construction_site_subcontracting_plan_import
   ``Transport``                                  construction_site_transport_plan_import
   ============================================== =========================


#. **Datele de bază pe care importul le caută după nume.** Importul creează
   **doar sarcini și sub-sarcini**; orice resursă trebuie să existe deja:

   - produsele în catalog (căutate după referință internă, nume, sau
     dicționarul de mapări), inclusiv cele de subcontractare;

   - angajați și departamente în *Resurse umane* (departamentul ține meseria);
   - utilaje în *Mentenanță*, cu costul pe oră completat;
   - vehicule în *Parc auto*, cu numărul de înmatriculare.

#. **Biblioteci Python.** ``openpyxl`` pentru ``.xlsx``, ``xlrd`` pentru
   ``.xls`` vechi. Ambele sunt declarate în manifest.

#. **Diacriticele nu cer nicio configurare.** Potrivirea numelor ignoră
   majusculele și diacriticele în cod, fără extensia ``unaccent``.
