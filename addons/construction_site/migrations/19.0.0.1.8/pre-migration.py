# The installation norm catalog (construction.product.norm and the norm
# fields it adds on the project, the task and the task material lines) moved
# out of construction_site into its own module, construction_site_norms.
#
# The records themselves must survive the split, so their ir_model_data rows
# are handed over to the new module *before* construction_site is reloaded.
# Without this, the model/field/view rows would look like leftovers of
# construction_site at the end of the loading and would be dropped --
# together with the columns holding the norm data.
import logging

_logger = logging.getLogger(__name__)

NEW_MODULE = "construction_site_norms"

# Explicit xml ids declared in the data files that moved.
MOVED_XMLIDS = [
    # views / actions / menus
    "construction_product_norm_view_list",
    "construction_product_norm_view_form",
    "construction_product_norm_view_search",
    "construction_product_norm_view_list_applicable",
    "action_construction_product_norm",
    "action_construction_product_norm_projects",
    "construction_site_menu_norms",
    "construction_site_menu_norms_projects",
    "project_view_form_norms_inherit",
    "project_task_product_list_view_norms",
    "view_task_form2_norms_inherited",
    # security
    "access_construction_product_norm_user",
    "access_construction_product_norm_manager",
    "construction_product_norm_company_rule",
    # model + fields reflected by the ORM
    "model_construction_product_norm",
    "field_project_project__norm_ids",
    "field_project_project__applicable_norm_count",
    "field_project_task_product__norm_time_unit",
    "field_project_task_product__normed_hours",
    "field_project_task_product__effective_normed_hours",
    "field_project_task__material_normed_hours",
    "field_project_task__material_effective_normed_hours",
]

# Everything reflected for the moved model itself (its own fields and the
# selection values of norm_scope).
MOVED_PATTERNS = [
    "field_construction_product_norm__%",
    "selection__construction_product_norm__%",
]


def migrate(cr, version):
    if not version:
        return

    # The new module is auto_install, but force it anyway: the handed-over
    # records must belong to a module that is loaded in this very run.
    cr.execute(
        """
        UPDATE ir_module_module
           SET state = 'to install'
         WHERE name = %s
           AND state = 'uninstalled'
        """,
        (NEW_MODULE,),
    )
    if cr.rowcount:
        _logger.info("construction_site: marking %s for installation", NEW_MODULE)
    else:
        cr.execute("SELECT state FROM ir_module_module WHERE name = %s", (NEW_MODULE,))
        row = cr.fetchone()
        if not row:
            # The new module is not on the addons path: the norm code is gone
            # either way, so still hand the xml ids over -- that is what keeps
            # the recorded norms in place until the module is deployed.
            _logger.warning(
                "construction_site: %s is not available on the addons path; "
                "the norm catalog will stay in the database but inactive "
                "until the module is deployed", NEW_MODULE,
            )

    # Hand the xml ids over. The NOT EXISTS guard keeps the migration
    # idempotent: (module, name) is unique in ir_model_data.
    cr.execute(
        """
        UPDATE ir_model_data d
           SET module = %s
         WHERE d.module = 'construction_site'
           AND (d.name = ANY(%s) OR d.name LIKE ANY(%s))
           AND NOT EXISTS (
                   SELECT 1 FROM ir_model_data o
                    WHERE o.module = %s AND o.name = d.name
               )
        """,
        (NEW_MODULE, MOVED_XMLIDS, MOVED_PATTERNS, NEW_MODULE),
    )
    _logger.info(
        "construction_site: %s norm xml id(s) moved to %s",
        cr.rowcount, NEW_MODULE,
    )
