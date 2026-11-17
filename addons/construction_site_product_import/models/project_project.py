from odoo import models, fields, _
from odoo.exceptions import ValidationError

from .outline_reader import is_outline
from .xls_reader import as_text, cell, read_rows, read_table, to_float


class ProjectProject(models.Model):
    _name = "project.project"
    _inherit = ["project.project", "construction.site.import.mixin"]

    upload_materials_excel = fields.Binary(string="Import Plan from XLS File")

    def _importColumns(self):
        """Column layout to assume when the file carries no usable header."""
        return self.env['project.task.product.import']._rowDict()

    def parse_xls_data(self):
        columns, rows = read_table(
            self.upload_materials_excel, self._importColumns()
        )
        vals = []
        for offset, line in enumerate(rows):
            # Numbered the way the user sees it in Excel: 1 for the header row
            # plus 1 because spreadsheet rows start at 1.
            row_number = offset + 2
            product = cell(line, columns, "product")
            if not product:
                raise ValidationError(
                    _("Row %s: the product column is empty.", row_number)
                )
            product_id = self._import_resolve_product(
                {"name": as_text(product), "row": row_number}
            )
            vals.append({
                "product": product_id.id,
                "task": cell(line, columns, "task"),
                "qty": to_float(
                    cell(line, columns, "qty"), "qty", row_number, columns
                ),
            })
        return vals

    def import_xls(self):
        """Import the uploaded workbook, in whichever of the two shapes it has.

        The outline file plans the whole tree of tasks and every kind of
        resource on them; the flat one, still produced by older tooling, plans
        products on tasks that must already exist.  Which one it is can be read
        off the sheet, so the same field takes both.
        """
        self.ensure_one()
        if not self.upload_materials_excel:
            raise ValidationError(_("Please choose a file to import!"))
        rows = read_rows(self.upload_materials_excel)
        if is_outline(rows):
            counters = self._import_outline_rows(rows, self)
            self.upload_materials_excel = None
            return self._import_notification(counters)
        return self._import_flat_xls()

    def _import_flat_xls(self):
        """Import the flat, products-only template."""
        data = self.parse_xls_data()
        products_data = {}
        for d in data:
            task = d.get('task', False)
            product = d.get('product', False)
            qty = d.get('qty', False)
            if not task:
                raise ValidationError(_("Task column is required!"))
            if not products_data.get(task):
                products_data[task] = {}
            if not products_data[task].get(product):
                products_data[task][product] = {
                    'qty': 0,
                    'task': task
                }
            products_data[task][product]['qty'] += qty
        written = self.env['project.task']
        for task, pd in products_data.items():
            domain = ['&', '|', ('name', '=', task), ('reference', '=',  task), ('project_id', '=',  self.id)]
            task_id = self.env['project.task'].search(domain, limit=1)
            if not task_id:
                raise ValidationError(_("Task '%s' was not found in this project!" % task))
            for product, product_data in pd.items():
                task_id.task_product_ids = [(0, 0, {
                    'product_id': product,
                    'planned_qty': product_data['qty'],
                })]
            written |= task_id
        self._import_reveal(written, 'product')
        self.upload_materials_excel = None
        return True
