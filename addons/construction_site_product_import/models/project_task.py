from odoo import models, fields, _
from odoo.exceptions import ValidationError

from .outline_reader import is_outline
from .xls_reader import as_text, cell, read_rows, read_table, to_float


class ProjectTask(models.Model):
    _name = "project.task"
    _inherit = ["project.task", "construction.site.import.mixin"]

    reference = fields.Char(_("Internal Reference"))
    upload_materials_excel = fields.Binary(string="Import Plan from XLS File")

    def _importColumns(self):
        """Column layout to assume when the file carries no usable header."""
        return self.env['project.task.product.import']._rowDict()

    def _agregate(self, line, columns=None, row_number=0):
        if columns is None:
            columns = self._importColumns()
        product = cell(line, columns, "product")
        if not product:
            raise ValidationError(
                _("Row %s: the product column is empty.", row_number)
            )
        # The same lookup as the outline import: internal reference, name,
        # learned mapping, then name regardless of case -- so the flat file
        # stops creating a second copy of a product it simply failed to find.
        product_id = self._import_resolve_product(
            {"name": as_text(product), "row": row_number}
        )
        return {
            "product": product_id.id,
            "task": cell(line, columns, "task"),
            "qty": to_float(cell(line, columns, "qty"), "qty", row_number, columns),
        }

    def parse_xls_data(self):
        columns, rows = read_table(
            self.upload_materials_excel, self._importColumns()
        )
        vals = []
        for offset, line in enumerate(rows):
            # Numbered the way the user sees it in Excel: 1 for the header row
            # plus 1 because spreadsheet rows start at 1.
            val = self._agregate(line, columns=columns, row_number=offset + 2)
            if val:
                vals.append(val)
        return vals

    def import_xls(self):
        """Import the uploaded workbook, in whichever of the two shapes it has.

        The outline file plans sub-tasks and every kind of resource; the flat
        one, still produced by older tooling, plans products only.  Which one it
        is can be read off the sheet, so the same field takes both.
        """
        self.ensure_one()
        if not self.upload_materials_excel:
            raise ValidationError(_("Please choose a file to import!"))
        rows = read_rows(self.upload_materials_excel)
        if is_outline(rows):
            counters = self._import_outline_rows(rows, self.project_id, self)
            self.upload_materials_excel = None
            return self._import_notification(counters)
        return self._import_flat_xls()

    def _import_flat_xls(self):
        """Import the flat, products-only template.

        Extended by the manpower and equipment modules, which read their own
        columns off the same rows.
        """
        data = self.parse_xls_data()
        products_data = {}
        for d in data:
            task = d.get('task', False)
            product = d.get('product', False)
            qty = d.get('qty', False)
            if not products_data.get(task):
                products_data[task] = {}

            if not task:
                task_id = self
            else:
                domain = ['|', ('name', '=', task), ('reference', '=',  task), ('project_id', '=',  self.project_id.id), ('parent_id', '=',  self.id)]
                task_id = self.env['project.task'].search(domain, limit=1)
            if not task_id:
                task_id = self.env['project.task'].create({
                    'name': task or _('Products Task'),
                    'project_id': self.project_id.id,
                    'parent_id': self.id,
                    'partner_id': self.project_id.partner_id.id,
                    'sale_line_id': self.sale_line_id and self.sale_line_id.id or False
                })
            d.update({'task_id': task_id})
            if not products_data[task].get(product):
                products_data[task][product] = {
                    'qty': 0,
                    'task': task,
                    'task_id': task_id,
                }
            products_data[task][product]['qty'] += qty
        written = self.env['project.task']
        for task, pd in products_data.items():
            for product, product_data in pd.items():
                task_id = product_data.get('task_id')
                task_id.task_product_ids = [(0, 0, {
                    'product_id': product,
                    'planned_qty': product_data['qty'],
                })]
                written |= task_id
        self._import_reveal(written, 'product')
        self.upload_materials_excel = None
        return data
