# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
"""Chatter shared between a procurement document and the documents it generated.

A procurement, the purchase orders and the pickings created from it are three
views of the same request, so a message written on one of them has to be readable
on the others. The previous implementation mirrored a message by simply posting
it again on every linked document, which is what sent the same mail two or three
times to anybody following more than one of them.

The rule implemented here: a message is *notified* once, on the document where it
was written, and *mirrored* everywhere else as an internal note with no
recipients. ``mail.mt_note`` is not part of the default follower subscription, so
Odoo sends no mail for the copies - they only show up in the chatter. Being an
internal subtype also keeps the copy posted on a purchase order out of the
vendor's portal view.
"""

from markupsafe import Markup

from odoo.tools.translate import _

# Set on the records that are receiving a mirrored copy, so that the copy is
# never mirrored back to the document it came from.
MIRROR_CONTEXT_KEY = 'procurement_mirrored_message'

# Only what a human wrote travels between the documents: 'comment' covers both
# "Send message" and "Log note", 'email' covers an incoming reply. Everything
# Odoo posts by itself (tracked values, origin links, activity notifications,
# receipt confirmations) stays on the document that produced it.
MIRRORED_MESSAGE_TYPES = ('comment', 'email')


def should_mirror(record, message):
    """Tell whether `message`, posted on `record`, has to be mirrored.

    Callers check this before collecting the linked documents, so posting a
    tracking message costs no extra query.
    """
    if record.env.context.get(MIRROR_CONTEXT_KEY):
        # `message` is itself a copy; mirroring it again would bounce it back
        # and forth between the documents.
        return False
    return bool(message) and message.message_type in MIRRORED_MESSAGE_TYPES


def mirror_chatter_message(source, message, targets):
    """Show `message`, posted on `source`, in the chatter of `targets`.

    :param source: the single record the message was posted on.
    :param message: the ``mail.message`` returned by ``message_post``.
    :param targets: iterable of recordsets - the documents linked to `source`.
        They may belong to different models and are allowed to be empty.
    """
    if not should_mirror(source, message):
        return

    # `_()` looks for `self` or `env` in the caller's frame to pick the language;
    # this function has no `self`, hence the local.
    env = source.env
    body = Markup('<p><em>%(intro)s %(link)s</em></p>%(body)s') % {
        'intro': _("Message written on"),
        'link': source._get_html_link(),
        'body': message.body or '',
    }
    # Keep the original author on the copy, otherwise the note looks like it was
    # written by whoever happened to trigger the mirroring.
    author_values = (
        {'author_id': message.author_id.id} if message.author_id
        else {'email_from': message.email_from}
    )

    for recordset in targets:
        for target in recordset:
            # sudo(): the site manager writing on the procurement is not
            # necessarily allowed to write on the purchase order (nor the buyer
            # the other way round), and the copy is posted by the system anyway.
            target.sudo().with_context(**{MIRROR_CONTEXT_KEY: True}).message_post(
                body=body,
                # 'notification' plus the context key above give two independent
                # guards against a copy being mirrored again.
                message_type='notification',
                subtype_xmlid='mail.mt_note',
                partner_ids=[],
                **author_values,
            )
