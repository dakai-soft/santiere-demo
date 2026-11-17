# -*- coding: utf-8 -*-
"""Post-migration: aduce cele două ``mail.template`` ale modulului pe sintaxa
din Odoo 17+ și mută destinatarul pe câmpul corect.

Fișierele ``data/mail_template_data_sale.xml`` și ``..._purchase.xml`` sunt
declarate ``noupdate="1"``, deci corecțiile din fișierele de date nu ajung la
rândurile existente. Pe o instalare funcțională șabloanele rămân pe Jinja
(``${...}``), care nu se mai randează - mailul pleacă cu textul literal.

Se schimbă:

* ``subject`` (jsonb, traductibil): ``${expr}`` -> ``{{ expr }}``;
* ``email_from`` (text simplu): la fel;
* ``body_html`` (jsonb, traductibil): ``${expr}`` -> ``<t t-out="expr"/>``;
* ``email_to`` -> ``partner_to``. Șablonul punea un *id de partener* în
  ``email_to``, care așteaptă adrese de email separate prin virgulă, deci
  mailul pleca spre o adresă numerică. ``partner_to`` e câmpul pentru id-uri.

Se ating doar cele două șabloane ale modulului, identificate prin
``ir_model_data``. Șabloanele scrise de client nu sunt atinse: conversia lor ar
însemna interpretat de Jinja arbitrar, iar modulul are deja o unealtă dedicată
pentru corpurile de contract (``tools/legacy_migration``).
"""
import json
import logging
import re

_logger = logging.getLogger(__name__)

TEMPLATE_XMLIDS = ('template_contract_email_sale', 'template_contract_email_purchase')
VAR_RE = re.compile(r'\$\{(?P<expr>[^{}]*)\}')
# Coloanele traductibile sunt jsonb; restul sunt text simplu.
TRANSLATED = ('subject', 'body_html')
PLAIN = ('email_from',)


def _clean(expr):
    expr = expr.strip()
    for suffix in ('|safe', '| safe'):
        if expr.endswith(suffix):
            expr = expr[:-len(suffix)].strip()
    return expr


def _to_inline(text):
    """Câmpuri scalare: ${expr} -> {{ expr }}."""
    return VAR_RE.sub(lambda m: '{{ %s }}' % _clean(m.group('expr')), text)


def _to_qweb(text):
    """body_html: ${expr} -> <t t-out="expr"/>."""
    return VAR_RE.sub(
        lambda m: '<t t-out="%s"/>' % _clean(m.group('expr')).replace('"', "'"), text)


def _convert_value(value, convert):
    """Convertește o valoare de coloană, fie jsonb (dict), fie text simplu."""
    if isinstance(value, dict):
        return {lang: convert(text or '') for lang, text in value.items()}
    return convert(value or '')


def migrate(cr, version):
    if not version:
        return

    cr.execute(
        """
        SELECT res_id FROM ir_model_data
         WHERE module = 'smart_contract'
           AND model = 'mail.template'
           AND name = ANY(%s)
        """,
        (list(TEMPLATE_XMLIDS),),
    )
    template_ids = [row[0] for row in cr.fetchall()]
    if not template_ids:
        _logger.info('smart_contract: șabloanele de contract nu există, nimic de convertit.')
        return

    columns = list(TRANSLATED) + list(PLAIN) + ['email_to', 'partner_to']
    cr.execute(
        f"SELECT id, {', '.join(columns)} FROM mail_template WHERE id = ANY(%s)",
        (template_ids,))
    for row in cr.fetchall():
        record_id = row[0]
        values = dict(zip(columns, row[1:]))
        sets, params = [], []

        for column in TRANSLATED:
            value = values[column]
            if not value or '${' not in str(value):
                continue
            convert = _to_qweb if column == 'body_html' else _to_inline
            sets.append(f'{column} = %s::jsonb')
            params.append(json.dumps(_convert_value(value, convert)))

        for column in PLAIN:
            value = values[column]
            if value and '${' in str(value):
                sets.append(f'{column} = %s')
                params.append(_to_inline(str(value)))

        # Id de partener pus pe email_to: se mută pe partner_to, dacă acolo e gol.
        email_to = values['email_to']
        if email_to and '${' in str(email_to):
            if not values['partner_to']:
                sets.append('partner_to = %s')
                params.append(_to_inline(str(email_to)))
            sets.append('email_to = NULL')

        if not sets:
            continue
        params.append(record_id)
        cr.execute(
            f"UPDATE mail_template SET {', '.join(sets)} WHERE id = %s", params)
        _logger.info('smart_contract: șablonul de mail %s adus pe sintaxa din 19.',
                     record_id)
