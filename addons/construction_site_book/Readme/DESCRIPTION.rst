Cartea construcției (cartea tehnică a construcției) a unui șantier: un singur
PDF, cu OPIS-ul (cuprinsul) la început, apoi toate documentele alese de
managerul de șantier, indiferent de format (pdf, docx, xlsx, imagini...).

* **Documentele**: propuse de **reguli** puse de implementator (sursa, de exemplu
  șantierul, sarcinile sau recepțiile de materiale; domeniul; calea spre șantier
  și spre sarcină; capitolul). Managerul de șantier alege ce intră, ordonează,
  corectează titlul, codul și data.
* **Tipul cărții** (adus de localizare): capitole, reguli, documente obligatorii
  cu responsabil și etapă; lista de verificare pe carte, avertisment la generare,
  anomalie la închiderea șantierului pentru etapa recepției.
* **O singură variantă** pentru fiecare document: fișierul atașat, așa cum e.
  Tipurile permise sunt configurate (de exemplu, desenele dwg nu intră).
* **Generarea**: managerul de șantier doar o pornește. Documentele pleacă în
  fundal, unul câte unul, la serverul de conversie (docgate), care le
  convertește, completează șabloanele cu valorile cheilor, face OPIS-ul (din
  datele trimise de Odoo, cu șablonul firmei sau al serverului), le
  concatenează și numerotează paginile, în PDF/A-2b. Odoo nu randează nimic.
* **La final**: inițiatorul, managerul de șantier și superiorii lui ierarhici
  sunt notificați (în Odoo și pe e-mail). Cartea se descarcă din Odoo sau din
  linkul serverului, după unde e păstrată (setare pe companie).
