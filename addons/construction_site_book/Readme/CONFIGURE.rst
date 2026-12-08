#. *Șantier → Configurare → Setări → Cartea construcției*: adresa serverului
   de conversie, apoi **Connect to the server** (opțional cu codul de activare
   primit de la Dakai). Token-ul și secretul mesajelor se primesc și se salvează
   singure, după aprobarea Dakai (imediat, cu cod); administratorii sunt anunțați
   în canalul *Conversion server*. Apoi: unde se păstrează cartea (Odoo
   sau serverul); tipurile de fișiere permise; opțional, șablonul DOCX al OPIS-ului
   (``{{santier}}``, ``{{beneficiar}}``, ``{{data}}`` și un rând de tabel cu
   ``{{rand.nr}}``, ``{{rand.denumire}}``, ``{{rand.cod}}``, ``{{rand.data}}``, ``{{rand.pagini}}``).
#. *Reguli* (administratorul sistemului): ce documente sunt propuse cărții și în
   ce capitol. La instalare există trei: documentele șantierului, ale sarcinilor
   și ale recepțiilor de materiale terminate.
#. *Capitole*: ordinea capitolelor în carte.
#. Callback-ul serverului vine la ``<adresa Odoo>/construction_site_book/callback/<id>``:
   serverul de conversie trebuie să poată ajunge la adresa Odoo (``web.base.url``).
   Dacă nu ajunge, Odoo verifică starea la fiecare rulare a cron-ului (5 minute).
