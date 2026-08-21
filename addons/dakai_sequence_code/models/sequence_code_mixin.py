# -*- coding: utf-8 -*-
from odoo import api, fields, models


class SequenceCodeMixin(models.AbstractModel):
    """Model abstract reutilizabil: o inregistrare care „detine” o ir.sequence
    proprie si distribuie coduri/numere din ea.

    Configurare (se suprascrie pe modelul concret, ca atribute de clasa):
        _sequence_field         numele campului Many2one("ir.sequence") de pe model
        _sequence_prefix_field  numele unui camp Char editabil cu prefixul (optional)
        _sequence_padding       numarul de cifre (padding)
        _sequence_implementation 'no_gap' (fara goluri, cu lock) sau 'standard'
        _sequence_number_next   numarul de start

    Secventa se creeaza automat la create() daca lipseste, idempotent (nu apar
    duplicate) si scoped pe companie daca modelul are company_id. Prefixul se
    sincronizeaza automat cand se modifica campul de prefix.
    """
    _name = "dakai.sequence.code.mixin"
    _description = "Mixin: ir.sequence auto-creata si legata de inregistrare"

    # ---- configurare implicita (se suprascrie pe modelul concret) ----
    _sequence_field = "sequence_id"
    _sequence_prefix_field = None
    _sequence_padding = 5
    _sequence_implementation = "no_gap"
    _sequence_number_next = 1
    # True  -> secventa se creeaza automat la create() (ex. Contract Set: mereu are secventa)
    # False -> secventa se creeaza doar la cerere, prin _next_code()/_get_or_create_sequence()
    #          (ex. project.project: doar proiectele configurate primesc secventa)
    _sequence_auto_create = True

    # ---- helperi interni ----
    def _sequence_code_key(self):
        """Cod tehnic stabil, folosit pentru a regasi secventa chiar daca
        legatura Many2one s-a pierdut (unic per inregistrare)."""
        self.ensure_one()
        return "%s,%s" % (self._name, self.id)

    def _sequence_prefix(self):
        self.ensure_one()
        if not self._sequence_prefix_field:
            return False
        raw = (self[self._sequence_prefix_field] or "").strip()
        return (raw + "-") if raw else False

    def _sequence_name(self):
        self.ensure_one()
        return "%s - %s" % (self._description, self.display_name or self._sequence_code_key())

    def _sequence_vals(self):
        """Valorile pentru crearea ir.sequence. Se poate suprascrie pentru
        personalizari suplimentare."""
        self.ensure_one()
        vals = {
            "name": self._sequence_name(),
            "code": self._sequence_code_key(),
            "prefix": self._sequence_prefix(),
            "padding": self._sequence_padding,
            "number_next": self._sequence_number_next,
            "number_increment": 1,
            "implementation": self._sequence_implementation,
        }
        if "company_id" in self._fields and self.company_id:
            vals["company_id"] = self.company_id.id
        return vals

    # ---- API public ----
    def _get_or_create_sequence(self):
        """Intoarce secventa legata, cream-o o singura data daca lipseste.
        Idempotent: nu creeaza niciodata un duplicat."""
        self.ensure_one()
        Seq = self.env["ir.sequence"].sudo()
        seq = self[self._sequence_field]
        if not seq:
            # recuperare dupa codul tehnic stabil (daca legatura s-a pierdut)
            seq = Seq.search([("code", "=", self._sequence_code_key())], limit=1)
        if not seq:
            seq = Seq.create(self._sequence_vals())
        if self[self._sequence_field].id != seq.id:
            self.sudo().write({self._sequence_field: seq.id})
        return seq

    def _sync_sequence(self):
        """Actualizeaza prefixul/padding-ul pe secventa existenta (NU creeaza alta)."""
        for rec in self:
            seq = rec[rec._sequence_field]
            if seq:
                seq.sudo().write({
                    "prefix": rec._sequence_prefix(),
                    "padding": rec._sequence_padding,
                })

    def _next_code(self):
        """Urmatorul cod/numar din secventa legata (o creeaza daca lipseste)."""
        self.ensure_one()
        return self._get_or_create_sequence().next_by_id()

    # ---- ORM ----
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if self._sequence_auto_create:
            for rec in records:
                if not rec[rec._sequence_field]:
                    rec._get_or_create_sequence()
        return records

    def write(self, vals):
        res = super().write(vals)
        if self._sequence_prefix_field and self._sequence_prefix_field in vals:
            self._sync_sequence()
        return res
