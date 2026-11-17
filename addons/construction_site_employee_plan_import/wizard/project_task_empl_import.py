from odoo import models

from odoo.addons.construction_site_product_import.models.xls_reader import (
    DEFAULT_COLUMNS,
    cell,
    to_float,
)


class ProjectTaskProductImport(models.TransientModel):
    _inherit = "project.task.product.import"

    def _rowDict(self, cols=None):
        cols = super()._rowDict(cols)
        cols.setdefault('hours_qty', DEFAULT_COLUMNS['hours_qty'])
        cols.setdefault('hours_cost', DEFAULT_COLUMNS['hours_cost'])
        return cols

    def _agregate(self, line, columns=None, row_number=0):
        if columns is None:
            columns = self._rowDict()
        vals = super(ProjectTaskProductImport, self)._agregate(
            line, columns=columns, row_number=row_number
        )
        if not vals:
            return vals
        # A blank cell counts as zero: a materials-only file leaves the hour
        # columns empty and still has to import.
        vals.update({
            'hours_qty': to_float(
                cell(line, columns, 'hours_qty'), 'hours_qty', row_number, columns
            ),  #nr ore
            'hours_cost': to_float(
                cell(line, columns, 'hours_cost'), 'hours_cost', row_number, columns
            ),  #cost/ora
            })
        return vals
    
    def _execute_flat(self):
        data = super(ProjectTaskProductImport, self)._execute_flat()
        colect = {}
        for d in data:
            if d.get('hours_qty', 0) == 0:
                continue
            if d.get('task_id') not in colect:
                colect[d.get('task_id')] = {}
            if d.get('hours_cost', 0) not in colect[d.get('task_id')]:
                colect[d.get('task_id')][d.get('hours_cost')] = 0
            colect[d.get('task_id')][d.get('hours_cost')] += d.get('hours_qty')
        
        for task_id, hours_dict in colect.items():
            # hourly_cost is computed (an HR field), the file's cost is not written
            task_id.task_employee_ids = [
                (0, 0, {
                    'planned_hours': hours,
                    })
                for hours in hours_dict.values()
                ]
            self._import_reveal(task_id, 'employee')
        return data
