Nu are nicio configurare proprie. Se instalează automat (``auto_install``) când
sunt instalate ``construction_site_product_import`` și
``construction_site_transport``.

De verificat înainte de primul import:

#. **Vehiculele există în Parc auto**, cu numărul de înmatriculare completat.
   Importul nu creează vehicule.

#. **Costul pe kilometru.** Linia își calculează costul din datele vehiculului;
   coloana *Cost unitar* din fișier scrie ``km_cost`` pe linie, deci o poți
   folosi când tariful planificat diferă de cel din fișa vehiculului.

#. **Unitatea coloanei de cantitate este kilometrul**, nu ora. Un fișier care
   planifică ore de transport va încărca ore ca și cum ar fi kilometri.

#. **Blocul are două coloane** după numele vehiculului: kilometri și cost pe
   kilometru. Ce este mai la dreapta nu se citește.
