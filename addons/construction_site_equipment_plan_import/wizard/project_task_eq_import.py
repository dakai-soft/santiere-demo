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
        cols.setdefault('ehours_qty', DEFAULT_COLUMNS['ehours_qty'])
        cols.setdefault('ehours_cost', DEFAULT_COLUMNS['ehours_cost'])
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
            'ehours_qty': to_float(
                cell(line, columns, 'ehours_qty'), 'ehours_qty', row_number, columns
            ),  #nr ore
            'ehours_cost': to_float(
                cell(line, columns, 'ehours_cost'), 'ehours_cost', row_number, columns
            ),  #cost/ora
            })
        return vals
    
    def _execute_flat(self):
        data = super(ProjectTaskProductImport, self)._execute_flat()
        colect = {}
        for d in data:
            if d.get('ehours_qty', 0) == 0:
                continue
            if d.get('task_id') not in colect:
                colect[d.get('task_id')] = {}
            if d.get('ehours_cost', 0) not in colect[d.get('task_id')]:
                colect[d.get('task_id')][d.get('ehours_cost')] = 0
            colect[d.get('task_id')][d.get('ehours_cost')] += d.get('ehours_qty')
        
        for task_id, hours_dict in colect.items():
            task_id.task_equipment_ids = [
                (0, 0, {
                    'planned_hours': hours,
                    })
                for cost, hours in hours_dict.items()
                ]
            self._import_reveal(task_id, 'equipment')
        return data
