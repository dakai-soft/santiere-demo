# -*- coding: utf-8 -*-
{
    "name": "Dakai Sequence Code Mixin",
    "summary": "Mixin reutilizabil: creare si gestionare automata a unei ir.sequence legate de o inregistrare",
    "description": """
Mixin abstract (dakai.sequence.code.mixin) pentru orice model care „detine” o
ir.sequence proprie si distribuie coduri/numere din ea.

Rezolva pattern-ul copiat in mai multe module (numar contract, cod task de proiect,
serie produs etc.): in loc sa ceri utilizatorului sa creeze manual o ir.sequence si
sa o lege, secventa se creeaza automat, idempotent (niciodata duplicat), scoped pe
companie, cu prefix/padding configurabile.

Utilizare pe un model concret:

    class MyModel(models.Model):
        _name = "my.model"
        _inherit = ["dakai.sequence.code.mixin"]

        _sequence_field = "serial_id"           # Many2one("ir.sequence") pe acest model
        _sequence_prefix_field = "seq_prefix"   # Char editabil cu prefixul (optional)
        _sequence_padding = 5

        serial_id = fields.Many2one("ir.sequence")
        seq_prefix = fields.Char()

    # apoi:  record._next_code()  -> urmatorul numar
""",
    "version": "19.0.1.0.0",
    "author": "Dakai SOFT SRL",
    "website": "https://www.dakai.ro",
    "category": "Technical",
    "depends": ["base"],
    "data": [],
    "installable": True,
    "application": False,
    "license": "OPL-1",
}
