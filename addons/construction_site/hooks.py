from odoo import api, SUPERUSER_ID
from datetime import datetime

_STAGE_ACTION_XMLIDS = (
    'project.open_view_project_all_group_stage',
    'project.open_view_project_all_config_group_stage',
)


def _project_stage_actions(env):
    """Return the project stage actions that actually exist.

    The XML ids changed across Odoo versions, so resolve them defensively
    to avoid breaking (un)installation when one of them is absent.
    """
    actions = env['ir.actions.act_window']
    for xmlid in _STAGE_ACTION_XMLIDS:
        action = env.ref(xmlid, raise_if_not_found=False)
        if action:
            actions |= action
    return actions


def uninstall_hook(env):
    _project_stage_actions(env).write({
        'domain': "[]",
        })


def post_init_hook(env):
    _project_stage_actions(env).write({
        'domain': "[('is_construction_site','=',False)]",
        })
