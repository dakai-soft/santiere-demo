Importă într-un singur fișier Excel, cu o singură foaie, tot planul unui șantier:
**sarcini, sub-sarcini** și, pentru fiecare, **materialele, manopera, utilajele,
subcontractările și transportul** planificate.

Fișierul este o schemă (*outline*): coloana în care începe un rând arată nivelul
lui. Sarcina se scrie în coloana A, sub-sarcina cu o coloană mai la dreapta, iar
blocul de resurse al unei sarcini tot cu o coloană mai la dreapta decât ea::

    A            B                 C                D      E
    Fundatie
                 Produse           Beton C25/30     120    310   2026-03-01
                                   Fier beton       4500   5.2   2026-03-04
                 Angajati          Zidar            80     26
                 Cofraje
                                   Produse          Panel  40    95

O sarcină este un nume, opțional urmat de o dată — termenul ei. O resursă are
patru coloane și nimic mai mult: numele ei, cantitatea planificată, costul
unitar planificat și data planificată. Ultima poate lipsi, și atunci linia
păstrează data pe care o are deja — pentru o linie nouă, data sarcinii.

Fișierul nu conține ID-uri sau coduri externe, doar nume — și de aceea poate fi
**reimportat**: la a doua încărcare sarcinile și liniile existente sunt
actualizate după nume, nu duplicate. Este exact ce trebuie când devizul se
revizuiește în Excel.

Importul creează **doar sarcini și sub-sarcini** — ele sunt structura planului.
Orice resursă trebuie să existe deja în baza de date, iar potrivirea numelor
ignoră majusculele și diacriticele, fără extensii de bază de date.

Formatul plat anterior (un produs pe rând: Produs | Sarcină | Cantitate)
continuă să funcționeze pe același câmp: modulul recunoaște singur despre care
dintre cele două formate este vorba.

Blocurile de manoperă, utilaje, subcontractări și transport sunt aduse de
modulele-punte corespunzătoare; un bloc pentru care modulul lipsește nu este
ignorat în silență, ci raportat.
