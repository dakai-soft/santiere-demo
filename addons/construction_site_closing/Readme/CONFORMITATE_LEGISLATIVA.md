# Conformitate legislativă — Închidere șantier

Modulul organizează închiderea operațională și contabilă a unui șantier în Odoo. Nu emite
documente oficiale de recepție.

| Aspect | Situație |
|--------|----------|
| **Recepția lucrărilor** | Data închiderii este o dată internă. Documentul de închidere **nu înlocuiește** procesul-verbal de recepție la terminarea lucrărilor și nici recepția finală, reglementate de HG nr. 273/1994 (Regulamentul de recepție a construcțiilor). |
| **Garanția lucrărilor** | *Garanție (luni)* și *Sfârșit garanție* sunt introduse / calculate din contract. Modulul **nu stabilește** termenele legale și **nu înlocuiește** răspunderea executantului din Legea nr. 10/1995 privind calitatea în construcții (inclusiv pentru vicii ascunse și structurale) sau din Codul civil. Închiderea definitivă nu stinge aceste obligații. |
| **Garanții de bună execuție** | Reținerile și restituirea lor nu sunt gestionate aici (vezi `account_guarantee_mgmt`). |
| **Evidența stocurilor și contabilitate** | Consumul și retururile se fac cu documente de stoc Odoo; la evaluarea periodică, verificarea contabilă rămâne la contabil (închiderea de inventar). Nimic nu se șterge: documentele rămân pentru arhivare și control. |
| **Arhivare** | Arhivarea în Odoo ascunde înregistrările din listele de lucru; nu este arhivarea documentelor justificative cerută de legislația contabilă. |
