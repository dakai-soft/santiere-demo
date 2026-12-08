# Conformitate legislativă — Cartea tehnică a construcției

## Pentru audit și compliance

Sursa: `HG 273/1994` privind aprobarea Regulamentului privind recepția construcțiilor, forma
consolidată din 24.09.2019 (modificări prin `HG 940/2006`, `HG 1303/2007`, `HG 444/2014`,
`HG 343/2017`), publicată pe portalul `edirect.e-guvernare.ro`.

### Art. 37 alin. (1) — conținutul
> **Legea Zice:** *„Cartea tehnică a construcției, al cărei model este prevăzut în anexa nr. 6,
> cuprinde documentația privind proiectarea, documentația privind execuția, documentația privind
> recepția și documentația privind urmărirea comportării în exploatare și intervenții în timp
> asupra construcției.”*

**Modul Implementeaza:** tipul CTC cu capitolele A–D și centralizatorul. — **Conformitate:** `COMPLET`

### Art. 37 alin. (2) — predarea pe etape
> **Legea Zice:** *„a) documentația privind proiectarea actualizată la data recepției la terminarea
> lucrărilor și documentația privind execuția, la recepția la terminarea lucrărilor; b) documentația
> privind recepția, precum și documentația privind urmărirea comportării în exploatare și intervenții
> asupra construcției, la recepția finală a lucrărilor de construcții.”*

**Modul Implementeaza:** etapa fiecărei cerințe (A, B: *La terminarea lucrărilor*; C, D: *La recepția
finală*; intervențiile ulterioare: *În exploatare*); închiderea cu garanție cere prima etapă,
cea definitivă și a doua. — **Conformitate:** `COMPLET`

### Anexa nr. 6, norme, pct. 7–10 — documentele fiecărui capitol
> **Legea Zice:** *„7. Documentația privind proiectarea (capitolul A) va cuprinde: a) acte referitoare
> la tema de proiectare […]; b) autorizația de construire; […]”* (textul integral al fiecărei litere
> e păstrat în descrierea cerinței).

**Modul Implementeaza:** câte o cerință pe literă (A.a–A.g, B.a–B.f, C.a–C.b, D.a–D.h), cu textul
legal în descriere; cele cu „dacă este cazul” sau condiționate de un eveniment sunt opționale. —
**Conformitate:** `PARTIAL` (o cerință e îndeplinită de cel puțin un document legat de ea; conținutul
documentului îl verifică managerul și comisia de recepție)

### Pct. 11 — forma redusă
> **Legea Zice:** *„Pentru obiectele de construcție clădiri de locuit până la două niveluri și anexe
> gospodărești, precum și pentru cele de mică importanță cum ar fi garduri, cabine poartă etc., cartea
> tehnică a construcției se rezumă la autorizația de construire, procesele-verbale de recepție la
> terminarea lucrărilor și procesul-verbal de recepție finală la expirarea perioadei de garanție,
> precum și alte evenimente deosebite în viața construcției.”*

**Modul Implementeaza:** tipul „formă redusă”, cu aceste patru cerințe. — **Conformitate:** `COMPLET`

### Pct. 12 — indicativul dosarelor
> **Legea Zice:** *„fiecare dosar va purta un indicativ format din litera corespunzătoare capitolului
> (A, B, C, D) și din numărul de ordine, în cifre arabe, al dosarului.”*

**Modul Implementeaza:** indicativul fiecărui document în OPIS (A1, A2, B1…), într-o singură carte
PDF. — **Conformitate:** `SIMPLIFICAT` (documentele, nu dosarele fizice, primesc indicativ)

### Pct. 15 — cine întocmește
**Modul Implementeaza:** responsabilul fiecărei cerințe: proiectantul (pct. 7 și 10), investitorul
cu executantul și dirigintele (pct. 8), comisia de recepție (pct. 9), proprietarul sau utilizatorul
(jurnalul, intervențiile). — **Conformitate:** `COMPLET` (ca informație; semnăturile rămân pe documente)

### Anexele nr. 1–6 — modelele documentelor

> **Legea Zice:** *„În procesul-verbal de recepţie parţială, al cărui model este prevăzut în anexa nr. 1, se consemnează, în mod obligatoriu, după caz: starea părţii de construcţie recepţionate (...)”*; modelele proceselor-verbale de recepție la terminarea lucrărilor (anexa nr. 2) și finală (anexa nr. 4) și ale celor de suspendare a acestora (anexele nr. 3 și 5); *„Cartea tehnică a construcţiei, al cărei model este prevăzut în anexa nr. 6”* (art. 37 alin. (1)), cu fișa de date sintetice.

**Modul Implementeaza:** câte un document DOCX pentru fiecare model (`data/docx/`, generat de `tools/gen_templates.py`
din textul anexelor), cu spațiile de completat înlocuite de chei, și șabloanele de chei
(`data/construction_book_key_template_data.xml`) cu nivelul și sursa fiecărei chei. Membrii comisiei și
participanții sunt tabele (un rând pe persoană), ca în modele. Listele anexate proceselor-verbale (lucrările
neremediate, piesele lipsă etc.) rămân documente separate, întocmite de comisie. — **Conformitate:**
`COMPLET` pentru modelele anexelor nr. 1–5 și fișa de date sintetice din anexa nr. 6

### Pct. 19 — păstrarea
**Modul Implementeaza:** istoricul generărilor și PDF/A-2b (setare implicită). — **Conformitate:**
`PARTIAL` (păstrarea pe toată durata construcției ține de politica de arhivare a proprietarului)
