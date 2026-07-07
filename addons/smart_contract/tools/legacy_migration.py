# -*- coding: utf-8 -*-
"""Pure (Odoo-free) helpers used to migrate the legacy ``${...}`` parser
syntax to the new declarative ``<span class="sc-var" ...>`` tag format.

Kept dependency-free so it can be unit tested without a running Odoo
instance (see ``test_legacy_migration.py``).
"""
import re

# Maps the legacy KV column name (the trailing segment of an
# ``attrelation.key.col`` / ``localrelation.key.col`` expression) to the new
# ``data-type`` value used by the declarative parser.
_COL_TYPE = {
    'text': 'text',
    'number': 'monetary',
    'number_float': 'float',
    'number_int': 'integer',
    'data': 'datetime',
    'data_date': 'date',
}

# Matches a single legacy variable ``${ ... }`` (no nested braces).
_LEGACY_RE = re.compile(r'\$\{([^}]+)\}')


def _span(sens, name, vtype, placeholder):
    """Render a single declarative span tag."""
    cls = 'sc-var sc-var--%s' % sens
    return (
        '<span class="%s" data-sens="%s" data-name="%s" data-type="%s">'
        '[%s]</span>'
    ) % (cls, sens, name, vtype, placeholder)


def convert_legacy_expr(expr):
    """Convert a single legacy expression (the content *between* the braces)
    to a ``(span_html, method_name)`` tuple.

    ``method_name`` is the bare method name (no parentheses) when the
    expression is a ``contract....()`` method call, otherwise ``None``.

    Returns ``(None, None)`` when the expression does not match any known
    legacy pattern (caller should leave the original text unchanged).
    """
    expr = expr.strip()
    if not expr:
        return None, None

    parts = expr.split('.')
    head = parts[0]

    if head == 'contract':
        if len(parts) < 2:
            return None, None
        if expr.endswith('()'):
            # ``contract.<...>.method()`` -> pull, collect method name.
            method_name = parts[-1][:-2]
            if not method_name:
                return None, None
            return _span('pull', expr, 'text', expr), method_name
        # ``contract.<path>`` -> pull text.
        return _span('pull', expr, 'text', expr), None

    if head in ('attrelation', 'localrelation'):
        # Legacy KV access was read-only -> always 'pull'.
        if len(parts) < 2:
            return None, None
        key = parts[1]
        if not key:
            return None, None
        col = parts[2] if len(parts) >= 3 else 'text'
        vtype = _COL_TYPE.get(col, 'text')
        name = '%s.%s' % (head, key)
        return _span('pull', name, vtype, key), None

    return None, None


def convert_legacy_text(text):
    """Convert every legacy ``${...}`` occurrence in ``text`` to the new
    declarative span format.

    Returns a ``(new_text, method_names)`` tuple where ``method_names`` is the
    ordered, de-duplicated list of method names that were converted from
    ``contract....()`` expressions (to be appended to the parser method
    allowlist). Expressions that do not match any known pattern are left
    unchanged.

    Accepts ``None``/empty input gracefully (returns it untouched).
    """
    if not text:
        return text, []

    methods = []
    seen = set()

    def _repl(match):
        expr = match.group(1)
        span_html, method_name = convert_legacy_expr(expr)
        if span_html is None:
            # Unknown pattern: leave the original ``${...}`` untouched.
            return match.group(0)
        if method_name and method_name not in seen:
            seen.add(method_name)
            methods.append(method_name)
        return span_html

    new_text = _LEGACY_RE.sub(_repl, text)
    return new_text, methods
