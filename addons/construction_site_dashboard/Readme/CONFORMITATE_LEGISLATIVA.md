# Conformitate legislativă — Dashboard-uri șantiere

Modulul produce **rapoarte de gestiune** (management reporting). Nu generează documente
contabile, fiscale sau declarații și nu modifică înregistrări.

| Aspect | Situație |
|--------|----------|
| **P&L companie** | Raport de gestiune pe tipurile de cont din planul de conturi al companiei. **Nu înlocuiește** contul de profit și pierdere din situațiile financiare anuale (OMFP 1802/2014) sau din raportările contabile semestriale; structura și clasificarea pot diferi de formularul oficial. Pentru raportările statutare folosiți rapoartele contabile ale localizării române. |
| **Monedă** | Sumele sunt în moneda companiei. Conversia valorilor din moneda proiectului folosește cursurile din Odoo, la regulile modulelor sursă. |
| **Date personale (GDPR)** | Rapoartele afișează doar proiecte, clienți (persoane juridice, de regulă) și managerii de proiect, fără date personale suplimentare. Accesul e limitat pe grupuri. |
| **Garanție și recepție** | *Data recepției*, *Sfârșit garanție* și starea *În garanție* vin din închiderea șantierului (date introduse de utilizator). Modulul **nu înlocuiește** procesele-verbale de recepție (HG nr. 273/1994) și nu verifică termenele de garanție sau răspunderea din Legea nr. 10/1995 privind calitatea în construcții. *Cost după recepție* este un indicator de gestiune, nu un provizion contabil. |
| **Încasat** | Doar plățile reconciliate pe factură. Nu înlocuiește fișa de cont a clientului sau balanța. |
| **Lucrări de construcții** | Contractatul și executatul vin din devize și situații de lucrări; modulul nu verifică conformitatea acestora cu legislația achizițiilor sau a lucrărilor de construcții. |
