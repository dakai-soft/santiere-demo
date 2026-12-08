# Ghid developer — Cartea construcției

## Pentru dezvoltatori

## 1. Arhitectură

| Model | Rol |
|-------|-----|
| `construction.book` | Cartea unui șantier (unică pe proiect); `action_collect`, `action_generate`, `_notification_partners` |
| `construction.book.line` | Un document: un atașament, titlu/cod/dată, capitol, `included`; rezultatul ultimei generări. Sau titlul unui capitol (`display_type = 'line_section'`, fără fișier, niciodată inclus) |
| `construction.book.rule` | Configurarea implementatorului: model sursă, domeniu, `project_path`, `task_path`, capitol |
| `construction.book.chapter` | Ordinea capitolelor; `code` (litera din indicativ), `type_id` |
| `construction.book.type`, `.requirement` | Tipul cărții (adus de localizare) și documentele obligatorii: `responsible`, `stage` (terminare / recepție finală / exploatare), `mandatory` |
| `construction.book.checklist` | Starea fiecărei cerințe pe carte: *provided* când un document inclus are `requirement_id` |
| `construction.book.generation` (+ `.item`) | O generare: copia documentelor la pornire și mașina de stări |
| `construction.book.server` | Clientul serverului de conversie: singurul loc care știe API-ul |

> ⚠️ **Odoo Enterprise.** `construction_site` depinde de `project_cash_flow`, care folosește
> câmpul Enterprise `project.task.planned_date_begin`. Pe Community modulul nu se instalează
> fără un modul care adaugă câmpul; nu livrăm unul.

### Capitolele ca titluri și ordinea

- `construction.book._sync_chapters()` ține câte un titlu pentru fiecare capitol al cărții (ale tipului ei,
  altfel cele comune, plus capitolele folosite de documente) și unul *Fără capitol* cât timp un document
  nu are capitol; apoi `_renumber()` pune secvențele în ordinea cărții: capitolele în ordinea lor,
  fiecare urmat de documentele lui în ordinea managerului.
- La salvarea listei (`write` cu `line_ids`), `_chapters_from_positions()` dă fiecărui document capitolul
  titlului sub care stă (mutarea prin tragere); un titlu tras în altă parte revine la locul capitolului.
- Spre server, ordinea rămâne `(chapter.sequence, chapter.id, sequence, id)` (`_snapshot`); titlurile nu pleacă.
- Renumerotarea nu marchează cartea *Modificată ulterior* (context `construction_book_renumber`);
  mutarea unui document, da.
- Migrarea `19.0.1.2.0` înlocuiește constrângerea de unicitate cu un index parțial (titlurile n-au fișier)
  și creează titlurile cărților existente.

### Șabloanele de chei

| Model | Rol |
|-------|-----|
| `construction.book.key.template` | Cheile, documentele DOCX (`attachment_ids`), cerințele furnizate, șabloanele incluse (`include_ids`, de ex. datele comune) |
| `construction.book.key` | `name` (ca în document: `{{name}}`), `label`, `level` (`project`/`task`), `source` (cale: `project.`, `task.`, `company.`), `required`, `columns` (o listă: coloanele tabelului) |
| `construction.book.key.value` | Valoarea pe obiectiv (`task_id`) sau pe proiect (`project_id`, cheile de proiect); `effective_value` și `origin` calculate |

- Pe proiect (`project.project.book_key_template_ids`, documentele șantierului): `_sync_book_keys()` creează o
  linie pe **înregistrare de cheie** (cheile unui document rămân ale lui, cele comune o dată), iar
  `_book_key_fields(template)` / `_book_key_rows(template)` dau cheile documentului acelui șablon.
- `project.task._sync_book_keys()` (la schimbarea `book_key_template_ids`): o linie pe cheie (cu cele incluse),
  cheile de proiect și pe proiect, documentele șablonului copiate o dată pe obiectiv
  (`ir.attachment.construction_book_key_template_id`, `construction_book_origin_id`).
- `construction.book.key.value._resolve()`: valoarea scrisă aici > obiectivele părinte (toate nivelurile) >
  proiect > `source` (`construction.book.key._read_source`, date ca `dd.mm.yyyy`) > lipsă.
- `project.task._book_key_fields()`: toate cheile obiectivului, aplatizate; `construction.book.line._fill_fields()`
  le trimite la server pentru documentele unui șablon de chei, plus `cod_document` și `data_document` ale rândului.
- Cheile listă (`columns`): valoarea are un rând pe linie, coloanele separate prin `|`; `project.task._book_key_rows()`
  și `construction.book.line._fill_rows()` le trimit ca `rows` (`{lista: [{coloană: valoare}]}`), iar serverul repetă
  rândul de tabel cu `{{lista.coloană}}`.
- `construction.book._line_vals()`: un document de șablon intră la prima cerință a șablonului pentru tipul
  cărții, în capitolul ei.

## 2. Generarea (asincronă)

Contractul serverului: docgate v1 (sesiunea „LibreOffice server”).
`queued → uploading → converting → assembling → done | failed | cancelled`, rulată de cron-ul
`ir_cron_construction_book_generation` (5 minute, trezit de `action_generate` și de callback).

1. `limits()` (`max_files_per_job`, `max_file_mb`), apoi `create_job(reference, callback_url,
   callback_secret, expected_files, options)`, cu `pdfa`, `sheet_fit`, `page_numbers`.
2. `upload_file` pentru fiecare document, câte o cerere (`X-Filename` percent-encoded,
   `X-Sha256`); după fiecare, commit (`ir.cron._commit_progress`): o întrerupere nu retrimite ce a
   plecat. Șablonul OPIS al firmei, dacă există, pleacă ca `opis_tpl`.
3. `convert(fill)`: `fill = {file_id: {"fields": {...}}}` pentru șabloane
   (`construction.book.line._fill_fields`); starea se citește cu `status` (callback-ul doar
   trezește cron-ul).
4. `assemble(order, bookmarks, page_numbers, opis, pdfa)`: `opis` sunt **date** (`fields`, `rows`,
   `template_file_id`); serverul face OPIS-ul, îl paginează și îl pune primul.
5. La `done`: `files[].start|end` și `opis.pages` din raport; `download` + atașament
   (`storage = odoo`, iar lucrarea se șterge de pe server) sau doar `result_url`
   (`storage = server`, link nou cu `link()`).
6. `_notify`: `message_post` cu partenerii: inițiatorul, managerul șantierului și lanțul
   `hr.employee.parent_id` al managerului.

Erori: `ConstructionBookServerError(retry=True)` (rețea, 5xx, 408, 429) se reîncearcă de
`MAX_ATTEMPTS` ori; celelalte opresc generarea, cu notificare.

## 3. Previzualizare și mesajele serverului

- `construction.book.line.action_preview`: o generare `kind = "preview"` cu un singur document:
  `create_job` → `upload_file` → `convert(fill)` → `file_pdf` (PDF-ul fișierului) → atașament pe
  linie, `delete`; mesaj doar solicitantului. `construction.book.generation_ids` arată doar
  generările cărții (`kind = "book"`).
- `/construction_site_book/docgate/webhook`: `X-Docgate-Signature: t=<unix>,v1=<HMAC(secret, "t.corp")>`,
  toleranță 5 minute; `construction.book.server._on_server_event` (`license.expiring`, `message`) →
  canalul `channel_conversion_server`, cu administratorii (șantier și sistem) ca membri.

## 3b. Conectarea (fără token introdus de mână)

`construction.book.server._connect(activation_code)` → `POST /v1/enroll` (datele firmei, adresa
Odoo, webhook-ul, `callback_headers`); `_poll_enrollment` (din cron) → `GET /v1/enroll/{id}` cu
`X-Enroll-Token` până la `approved` (cheia și `webhook_secret` se salvează în
`ir.config_parameter`, o singură dată) sau `rejected`. Butonul din setări:
`res.config.settings.action_construction_book_connect` (salvează întâi adresa).

## 3c. Notificările către Odoo

O singură intrare, `/construction_site_book/docgate/webhook`, înregistrată la server pentru
fiecare bază (`PUT /v1/endpoints/<db>` cu `url`, `token`, antetul `X-Odoo-Database`), la
conectare, la salvarea setărilor și înaintea unei lucrări dacă adresa s-a schimbat. Tokenul îl
generează Odoo (`construction_site_book.endpoint_token`); fiecare notificare îl aduce ca
`Authorization: Bearer` și semnează corpul (`X-Docgate-Signature: t=…,v1=HMAC(token, "t.corp")`,
toleranță 5 minute). `job.*` trezesc cron-ul; `license.expiring` și `message` merg în canalul
*Conversion server*; `ping` e doar verificare. Lucrările trimit `database`, nu `callback_url`.

## 4. Securitate

- Regulile se aplică cu `sudo` (sursele pot fi în afara drepturilor managerului), după
  `check_access("write")` pe carte. Documentele se descarcă prin
  `/construction_site_book/document/<line>`, care verifică accesul la linie.
- Callback: `/construction_site_book/callback/<generation>`, `X-Signature: sha256=HMAC(secret, body)`;
  secretul e vizibil doar pentru `base.group_system`.

## 5. Puncte de extensie

- Reguli noi: date (`construction.book.rule`) într-un modul care adaugă o sursă (de exemplu
  procesul-verbal de recepție, care se atașează pe recepție: îl ia deja regula *Recepții*).
- Alt server sau alt API: `construction.book.server`.
- Alt OPIS: șablonul DOCX al firmei (setări) sau datele din `construction.book.generation._opis_data`.
- Documente-șablon: `construction.book.line._fill_fields` (valorile cheilor) și
  `_generation_warnings` (avertismente, nu blocare); implementare în `construction_site_book_template`.
- Închiderea șantierului: `construction_site_book_closing` (verificarea *Cartea construcției*).
