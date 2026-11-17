from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from odoo.addons.construction_site_product_import.models.outline_reader import (
    is_outline,
)
from odoo.addons.construction_site_product_import.models.xls_reader import (
    DEFAULT_COLUMNS,
    as_text,
    cell,
    read_rows,
    read_table,
    to_float,
)

class ProjectTaskProductImport(models.TransientModel):
    _name = "project.task.product.import"
    _inherit = ["construction.site.import.mixin"]
    _description = _("Project Task Product Import Wizard")

    attachment_id = fields.Binary(string=_("XLS File"), required=True)
    task_id = fields.Many2one("project.task", _("Parent Task"))

    def _rowDict(self, cols=None):
        """Column positions of the import template.

        These are only the fallback: when the uploaded file has a header row we
        recognise, the positions are read from that header instead, so a
        template with or without a unit of measure column both import
        correctly.
        """
        cols = dict(cols or {})
        for key in ('product', 'task', 'qty', 'product_uom'):
            cols.setdefault(key, DEFAULT_COLUMNS[key])
        return cols

    def _agregate(self, line, columns=None, row_number=0):
        if columns is None:
            columns = self._rowDict()

        product = as_text(cell(line, columns, "product"))
        product_uom = as_text(cell(line, columns, "product_uom"))
        if columns.get('product_uom') is None and '/' in product:
            # With no column of its own, the template carries the unit of
            # measure glued to the name, as in "Ciment/kg".
            product, _sep, product_uom = product.rpartition('/')
            product = product.strip()
            product_uom = product_uom.strip()
        if not product:
            return {}

        # _import_creates_products() is False here, so the resolver reports a
        # name it cannot find instead of inventing an article -- but it still
        # tries the internal reference and the learned mappings first.
        product_id = self._import_resolve_product(
            {"name": product, "row": row_number}
        )
        return {
            "product": product_id.id,
            "task": as_text(cell(line, columns, "task")),
            "product_uom": product_uom,
            "qty": to_float(cell(line, columns, "qty"), "qty", row_number, columns),
        }


    def parse_xls_data(self):
        columns, rows = read_table(self.attachment_id, self._rowDict())
        vals = []
        for offset, line in enumerate(rows):
            # Numbered the way the user sees it in Excel: 1 for the header row
            # plus 1 because spreadsheet rows start at 1.
            val = self._agregate(line, columns=columns, row_number=offset + 2)
            if val:
                vals.append(val)
        return vals

    def execute(self):
        """Import the chosen workbook, in whichever of the two shapes it has."""
        self.ensure_one()
        rows = read_rows(self.attachment_id)
        if is_outline(rows):
            counters = self._import_outline_rows(
                rows, self.task_id.project_id, self.task_id
            )
            return self._import_notification(counters)
        return self._execute_flat()

    def _execute_flat(self):
        """Import the flat, products-only template.

        Extended by the manpower and equipment modules, which read their own
        columns off the same rows.
        """
        data = self.parse_xls_data()
        # Resolve each row's task to a real project.task record (creating
        # missing sub-tasks once) and aggregate planned qty per (task, product).
        tasks_by_key = {}
        products_data = {}
        for d in data:
            task = d.get('task') or False
            product = d.get('product', False)
            qty = d.get('qty', 0) or 0

            if task not in tasks_by_key:
                if not task:
                    task_id = self.task_id
                else:
                    task_id = self.env['project.task'].search([
                        '|', ('name', '=', task), ('reference', '=', task),
                        ('parent_id', '=', self.task_id.id),
                    ], limit=1)
                if not task_id:
                    task_id = self.env['project.task'].create({
                        'name': task or _('Products Task'),
                        'project_id': self.task_id.project_id.id,
                        'parent_id': self.task_id.id,
                        'partner_id': self.task_id.partner_id.id,
                        'sale_line_id': self.task_id.sale_line_id.id,
                    })
                tasks_by_key[task] = task_id
            task_id = tasks_by_key[task]
            d['task_id'] = task_id

            products_data.setdefault(task_id, {})
            products_data[task_id].setdefault(product, 0)
            products_data[task_id][product] += qty

        for task_id, pd in products_data.items():
            task_id.task_product_ids = [
                (0, 0, {'product_id': product, 'planned_qty': qty})
                for product, qty in pd.items() if product
            ]
            self._import_reveal(task_id, 'product')
        return data
            
            
            
            
