# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
"""Generate the DOCX templates of the Romanian construction book from the models of
HG 273/1994 (Regulamentul privind recepția construcțiilor, with HG 343/2017):

- anexa nr. 1: proces-verbal de recepție parțială;
- anexa nr. 2: proces-verbal de recepție la terminarea lucrărilor;
- anexa nr. 3: proces-verbal de suspendare a procesului de recepție la terminarea lucrărilor;
- anexa nr. 4: proces-verbal de recepție finală;
- anexa nr. 5: proces-verbal de suspendare a procesului de recepție finală;
- anexa nr. 6: fișa de date sintetice a cărții tehnice a construcției.

The dotted blanks of the models become {{keys}}, filled by the conversion server with the
values of the task (see data/construction_book_key_template_data.xml).

    python3 l10n_ro_construction_site_book/tools/gen_templates.py
"""
import os

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "docx")

# the common head of the reception reports (anexele nr. 1, 2 și 4)
HEAD = [
    ("p", "privind execuția lucrărilor de construcții aferente investiției {{investitie}}, lucrări executate "
          "în cadrul Contractului nr. {{contract_nr}} din {{contract_data}}, încheiat între {{investitor}} "
          "și {{executant}}"),
    ("p", "1. Imobilul care face obiectul investiției se identifică după cum urmează:"),
    ("p", "- adresa administrativă: {{adresa_administrativa}}"),
    ("p", "- număr cadastral/număr topografic: {{numar_cadastral}}"),
    ("p", "- număr carte funciară: {{carte_funciara}}"),
]
AUTHORIZATION = ("p", "2. Lucrările au fost executate în baza Autorizației de construire nr. {{autorizatie_nr}}, "
                      "eliberată de {{autorizatie_emitent}} la data de {{autorizatie_data}}, cu valabilitate "
                      "până la data: {{autorizatie_valabilitate}}.")
CLOSING = ("p", "Prezentul proces-verbal, conținând {{nr_file}} file și {{nr_anexe}} anexe numerotate, a fost "
                "încheiat astăzi, {{pv_data}}, în {{nr_exemplare}} exemplare.")
MEMBERS = ("tbl", ["Nume și prenume", "Autoritatea publică care l-a desemnat"],
           ["{{comisie_membri.nume}}", "{{comisie_membri.autoritate}}"])
PRESENT = ("tbl", ["Nume și prenume", "Calitatea", "Semnătura"],
           ["{{participanti.nume}}", "{{participanti.calitate}}", ""])
COMMISSION_SIGN = [
    ("b", "Comisia de recepție"),
    ("p", "Președinte: {{comisie_presedinte}}"),
    ("p", "Membri:"),
    ("tbl", ["Nume și prenume", "Semnătura"], ["{{comisie_membri.nume}}", ""]),
    ("p", "Alți participanți:"),
    ("p", "Proiectant: {{proiectant}}"),
    ("p", "Executant: {{executant}}"),
]

DOCUMENTS = {
    "pv_receptie_partiala.docx": [
        ("r", "Anexa nr. 1 la regulament (HG 273/1994)"),
        ("t", "PROCES-VERBAL DE RECEPȚIE PARȚIALĂ"),
        ("c", "Nr. {{pv_nr}} din {{pv_data}}"),
        ("p", "privind stadiul fizic de execuție a construcției aferente investiției {{investitie}}, lucrări "
              "executate în cadrul Contractului nr. {{contract_nr}} din {{contract_data}}, încheiat între "
              "{{investitor}} și {{executant}}"),
        *HEAD[1:],
        AUTHORIZATION,
        ("p", "3. Au mai fost prezenți:"),
        PRESENT,
        ("p", "4. Secretariatul a fost asigurat de {{diriginte_santier}} - diriginte de șantier autorizat în "
              "domeniul/domeniile {{diriginte_domenii}}, Autorizație nr. {{diriginte_autorizatie_nr}}."),
        ("p", "5. Stadiul fizic de execuție: {{stadiu_fizic}}"),
        ("p", "6. Alte mențiuni: {{alte_mentiuni}}"),
        ("p", "7. " + CLOSING[1]),
        ("s", "Executant,\t\tInvestitor,"),
        ("s", "{{executant}}\t\t{{investitor}}"),
        ("p", "Alți participanți:"),
    ],
    "pv_receptie_terminare.docx": [
        ("r", "Anexa nr. 2 la regulament (HG 273/1994)"),
        ("c", "APROB ADMITEREA/RESPINGEREA\nINVESTITOR\n{{investitor}}"),
        ("t", "PROCES-VERBAL DE RECEPȚIE\nla terminarea lucrărilor"),
        ("c", "Nr. {{pv_nr}} din {{pv_data}}"),
        *HEAD,
        AUTHORIZATION,
        ("p", "3. Comisia de recepție și-a desfășurat activitatea de la data: {{comisie_de_la}} până la data: "
              "{{comisie_pana_la}}, fiind formată din:"),
        ("p", "Președinte: {{comisie_presedinte}}"),
        ("p", "Membri:"),
        MEMBERS,
        ("p", "4. Au mai fost prezenți:"),
        PRESENT,
        ("p", "5. Secretariatul a fost asigurat de {{diriginte_santier}} - diriginte de șantier autorizat în "
              "domeniul/domeniile {{diriginte_domenii}}, Autorizație nr. {{diriginte_autorizatie_nr}}."),
        ("p", "6. Constatările comisiei de recepție la terminarea lucrărilor:"),
        ("p", "6.1. Capacități fizice realizate: {{capacitati_realizate}}"),
        ("p", "6.2. Nu au fost remediate aspectele consemnate în Procesul-verbal de suspendare a procesului de "
              "recepție la terminarea lucrărilor, inclusiv cele rezultate în urma expertizelor tehnice, "
              "ridicărilor topografice, încercărilor suplimentare, probelor, măsurătorilor și altor teste "
              "solicitate, în termenul de remediere, cuprinse în lista din anexa nr. 1 la prezentul proces-verbal."),
        ("p", "6.3. Nu au fost realizate măsurile prevăzute în avizul de securitate la incendiu și în "
              "documentația de execuție din punct de vedere al prevenirii și al stingerii incendiilor, cuprinse "
              "în lista din anexa nr. 2 la prezentul proces-verbal."),
        ("p", "6.4. Lucrările cuprinse în lista din anexa nr. 3 la prezentul proces-verbal prezintă vicii care nu "
              "pot fi înlăturate și care prin natura lor implică nerealizarea uneia sau a mai multor cerințe "
              "fundamentale, caz în care se impun expertize tehnice, reproiectări, refaceri de lucrări și altele."),
        ("p", "6.5. Valoarea finală a lucrărilor executate este de {{valoare_finala}} lei (cu și fără TVA)."),
        ("p", "6.6. Perioada de garanție: {{perioada_garantie}}"),
        ("p", "6.7. Alte constatări: {{alte_constatari}}"),
        ("p", "7. În urma constatărilor făcute, comisia de recepție decide: {{decizie}}"),
        ("p", "8. Comisia de recepție motivează decizia luată prin: {{motivare}}"),
        ("p", "9. Comisia de recepție recomandă luarea următoarelor măsuri: {{masuri_recomandate}}"),
        ("p", "10. " + CLOSING[1]),
        ("p", "11. Alte mențiuni: {{alte_mentiuni}}"),
        *COMMISSION_SIGN,
    ],
    "pv_receptie_finala.docx": [
        ("r", "Anexa nr. 4 la regulament (HG 273/1994)"),
        ("t", "PROCES-VERBAL DE RECEPȚIE FINALĂ"),
        ("c", "Nr. {{pv_nr}} din {{pv_data}}"),
        *HEAD,
        ("p", "2. Lucrările au fost supuse recepției la terminarea lucrărilor și prin Procesul-verbal nr. "
              "{{pv_terminare_nr}}/{{pv_terminare_data}} comisia de recepție la terminarea lucrărilor a propus: "
              "{{propunere_comisie_terminare}}"),
        ("p", "3. Termenul de garanție al lucrărilor: {{termen_garantie}}"),
        ("p", "4. Comisia de recepție finală și-a desfășurat activitatea de la {{comisie_de_la}} până la "
              "{{comisie_pana_la}}, fiind formată din:"),
        ("p", "Președinte: {{comisie_presedinte}}"),
        ("p", "Membri:"),
        MEMBERS,
        ("p", "5. Au mai fost prezenți:"),
        PRESENT,
        ("p", "6. În urma examinării lucrării și a documentelor cuprinse în cartea tehnică a construcției, "
              "comisia de recepție finală a constatat următoarele:"),
        ("p", "6.1. Lucrările au fost complet terminate la data de {{data_terminare_lucrari}}."),
        ("p", "6.2. Nu au fost remediate aspectele consemnate în Procesul-verbal de suspendare a procesului de "
              "recepție finală, inclusiv cele rezultate în urma expertizelor tehnice, ridicărilor topografice, "
              "încercărilor suplimentare, probelor, măsurătorilor și altor teste solicitate, în termenul de "
              "remediere, cuprinse în lista din anexa nr. 1 la prezentul proces-verbal."),
        ("p", "6.3. Cartea tehnică a construcției și fișa sintetică a lucrării: {{carte_tehnica_completa}}."),
        ("p", "6.4. Instrucțiunile de exploatare și urmărire a comportării în timp a obiectului: "
              "{{instructiuni_exploatare}}."),
        ("p", "6.5. Comportarea construcției de la terminarea ei până în prezent: {{comportare_constructie}}"),
        ("p", "7. În urma constatărilor făcute, comisia de recepție decide: {{decizie}}"),
        ("p", "8. Comisia de recepție motivează decizia luată prin: {{motivare}}"),
        ("p", "9. Comisia de recepție recomandă luarea următoarelor măsuri: {{masuri_recomandate}}"),
        ("p", "10. " + CLOSING[1]),
        ("p", "11. Alte mențiuni: {{alte_mentiuni}}"),
        *COMMISSION_SIGN[:4],
    ],
    "pv_suspendare_terminare.docx": [
        ("r", "Anexa nr. 3 la regulament (HG 273/1994)"),
        ("t", "PROCES-VERBAL DE SUSPENDARE\na procesului de recepție la terminarea lucrărilor"),
        ("c", "Nr. {{pv_nr}} din {{pv_data}}"),
        *HEAD,
        AUTHORIZATION,
        ("p", "3. Comisia de recepție și-a desfășurat activitatea de la data: {{comisie_de_la}} până la data: "
              "{{comisie_pana_la}}, fiind formată din:"),
        ("p", "Președinte: {{comisie_presedinte}}"),
        ("p", "Membri:"),
        MEMBERS,
        ("p", "4. Au mai fost prezenți:"),
        PRESENT,
        ("p", "5. Secretariatul a fost asigurat de {{diriginte_santier}} - diriginte de șantier autorizat în "
              "domeniul/domeniile {{diriginte_domenii}}, Autorizație nr. {{diriginte_autorizatie_nr}}."),
        ("p", "6. Constatările comisiei de recepție la terminarea lucrărilor:"),
        ("p", "6.1. Capacități fizice realizate: {{capacitati_realizate}}"),
        ("p", "6.2. Din documentația scrisă și desenată prezentată au lipsit sau sunt incomplete piesele "
              "prevăzute în lista din anexa nr. 1 la prezentul proces-verbal."),
        ("p", "6.3. Nu au fost finalizate/executate lucrările și cantitățile de lucrări cuprinse în lista din "
              "anexa nr. 2 la prezentul proces-verbal."),
        ("p", "6.4. Lucrările cuprinse în lista din anexa nr. 3 la prezentul proces-verbal au fost realizate "
              "necorespunzător, nu respectă prevederile proiectului, prezintă neconformități, neconcordanțe, "
              "defecte, deficiențe ori vicii a căror remediere este de durată și strict necesară pentru "
              "asigurarea utilității construcției conform destinației preconizate, potrivit Legii nr. 10/1995 "
              "privind calitatea în construcții, republicată."),
        ("p", "6.5. Alte constatări, inclusiv ca urmare a solicitărilor suplimentare ale comisiei: "
              "{{alte_constatari}}"),
        ("p", "7. În urma constatărilor făcute, comisia de recepție decide suspendarea procesului de recepție la "
              "terminarea lucrărilor, stabilind, împreună cu executantul, un termen de remediere de "
              "{{termen_remediere}} zile."),
        ("p", "8. Comisia de recepție motivează decizia luată prin: {{motivare}}"),
        ("p", "9. Comisia de recepție recomandă luarea următoarelor măsuri: {{masuri_recomandate}}"),
        ("p", "10. " + CLOSING[1]),
        ("p", "11. Alte mențiuni: {{alte_mentiuni}}"),
        *COMMISSION_SIGN,
    ],
    "pv_suspendare_finala.docx": [
        ("r", "Anexa nr. 5 la regulament (HG 273/1994)"),
        ("t", "PROCES-VERBAL DE SUSPENDARE\na procesului de recepție finală"),
        ("c", "Nr. {{pv_nr}} din {{pv_data}}"),
        *HEAD,
        ("p", "2. Lucrările au fost supuse recepției la terminarea lucrărilor și prin Procesul-verbal nr. "
              "{{pv_terminare_nr}}/{{pv_terminare_data}}, comisia de recepție la terminarea lucrărilor a propus: "
              "{{propunere_comisie_terminare}}"),
        ("p", "3. Termenul de garanție al lucrărilor: {{termen_garantie}}"),
        ("p", "4. Comisia de recepție finală și-a desfășurat activitatea de la {{comisie_de_la}} până la "
              "{{comisie_pana_la}}, fiind formată din:"),
        ("p", "Președinte: {{comisie_presedinte}}"),
        ("p", "Membri:"),
        MEMBERS,
        ("p", "5. Au mai fost prezenți:"),
        PRESENT,
        ("p", "6. În urma examinării lucrării comisia de recepție finală a constatat următoarele:"),
        ("p", "6.1. Lucrările au fost complet terminate la data de {{data_terminare_lucrari}}."),
        ("p", "6.2. Comportarea construcției de la terminarea ei până în prezent: {{comportare_constructie}}; "
              "viciile apărute, altele decât cele rezultate din exploatarea necorespunzătoare a construcției "
              "constatate de comisie, sunt enumerate în anexa nr. 1 la prezentul proces-verbal."),
        ("p", "7. În urma constatărilor făcute, comisia de recepție decide suspendarea procesului de recepție "
              "finală, stabilind, împreună cu executantul, un termen de remediere de {{termen_remediere}} zile."),
        ("p", "8. Comisia de recepție motivează decizia luată prin: {{motivare}}"),
        ("p", "9. Comisia de recepție recomandă luarea următoarelor măsuri: {{masuri_recomandate}}"),
        ("p", "10. " + CLOSING[1]),
        ("p", "11. Alte mențiuni: {{alte_mentiuni}}"),
        *COMMISSION_SIGN[:4],
    ],
    "fisa_date_sintetice.docx": [
        ("r", "Anexa nr. 6 la regulament (HG 273/1994) - Cartea tehnică a construcției"),
        ("t", "FIȘA DE DATE SINTETICE"),
        ("b", "1. Obiectul de construcție"),
        ("p", "Denumire: {{investitie}}"),
        ("p", "Localizare: {{adresa_administrativa}}"),
        ("b", "2. Investitorul"),
        ("p", "Denumire: {{investitor}}"),
        ("p", "Adresa: {{investitor_adresa}}"),
        ("b", "3. Delegații investitorului cu sarcini de verificare a calității construcției"),
        ("p", "{{delegati_investitor}}"),
        ("b", "4. Proiectantul lucrării"),
        ("p", "a) Unitate proiectant general - Denumire: {{proiectant}}; Adresa: {{proiectant_adresa}}"),
        ("p", "Unitate subproiectant: {{subproiectant}}"),
        ("p", "b) Șef de proiect: {{sef_proiect}}"),
        ("p", "c) Proiectanți de specialitate: {{proiectanti_specialitate}}"),
        ("b", "5. Verificatori de proiecte atestați, pe specialități"),
        ("p", "{{verificatori_proiect}}"),
        ("b", "6. Executantul construcției"),
        ("p", "a) Antreprenor general - Denumire: {{executant}}; Adresa: {{executant_adresa}}"),
        ("p", "Subantreprenori de specialitate: {{subantreprenori}}"),
        ("p", "b) Șef de șantier: {{sef_santier}}"),
        ("p", "c) Șef punct de lucru: {{sef_punct_lucru}}"),
        ("b", "7. Modificări intervenite în datele de la pct. 1-6"),
        ("p", "{{modificari_date}}"),
        ("b", "8. Experții tehnici atestați care au verificat calitatea și comportarea construcției"),
        ("p", "{{experti_tehnici}}"),
        ("b", "9. Comisia de recepție la terminarea lucrărilor"),
        ("p", "{{comisie_receptie_terminare}}"),
        ("b", "10. Comisia de recepție finală"),
        ("p", "{{comisie_receptie_finala}}"),
        ("p", "11. Data începerii execuției: {{data_incepere_executie}}"),
        ("p", "12. Data admiterii recepției la terminarea lucrărilor: {{data_receptie_terminare}}"),
        ("p", "13. Data admiterii recepției finale: {{data_receptie_finala}}"),
        ("p", "14. Gradul de seismicitate luat în calcul la proiectarea construcției: {{grad_seismicitate}}"),
        ("p", "15. Alte date: {{alte_date}}"),
    ],
}


def build(name, blocks):
    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(11)
    for kind, text, *rest in blocks:
        if kind == "tbl":
            table = document.add_table(rows=2, cols=len(text))
            table.style = "Table Grid"
            for i, header in enumerate(text):
                cell = table.rows[0].cells[i]
                cell.text = header
                cell.paragraphs[0].runs[0].bold = True
            for i, value in enumerate(rest[0]):
                table.rows[1].cells[i].text = value
            continue
        paragraph = document.add_paragraph()
        run = paragraph.add_run(text)
        if kind == "t":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run.bold, run.font.size = True, Pt(14)
        elif kind == "c":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif kind == "r":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run.italic, run.font.size = True, Pt(9)
        elif kind == "b":
            run.bold = True
    path = os.path.join(OUT, name)
    document.save(path)
    return path


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, blocks in DOCUMENTS.items():
        print(build(name, blocks))
