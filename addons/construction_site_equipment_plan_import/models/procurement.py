from odoo import models, fields

from odoo.addons.construction_site_product_import.models.xls_reader import (
    cell,
    to_float,
)


class ProjectProcurement(models.Model):
    _inherit = "project.site.procurement"

    def _agregate(self, line, columns=None, row_number=0):
        if columns is None:
            columns = self._importColumns()
        vals = super(ProjectProcurement, self)._agregate(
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


    def _setItemLineKey(self, d):
        key = super(ProjectProcurement, self)._setItemLineKey(d)
        return f"{key}-{d.get('hours_cost')}"
    
    def _updateProductItem(self, old, new):
        value = super(ProjectProcurement, self)._updateProductItem(old, new)
        value.update({
                'ehours_qty': float(old.get('ehours_qty', 0)) + float(new.get('ehours_qty', 0)),
                'ehours_cost': float(new.get('ehours_cost')),
            })
        return value
    
    def _generateProcurementItemValue(self, itemline):
        value = super(ProjectProcurement, self)._generateProcurementItemValue(itemline)
        value.update({
                'e_planned_hours': itemline.get('ehours_qty', 0),
                'e_hourly_cost': itemline.get('ehours_cost', 0)
            })
        return value
        
    def executeProcurement(self):
        res = super(ProjectProcurement, self).executeProcurement()
        if self.state == 'to-purchase':
            self.task_product_ids.action_add_equipment_plan()
        return res
    

class MakeProcurementProduct(models.Model):
    _inherit = "project.site.procurement.product"
    
    e_planned_hours = fields.Float()
    e_hourly_cost = fields.Float()
    
    def action_add_equipment_plan(self):
        for s in self:
            if s.e_planned_hours == 0:
                continue
            s.task_id.task_equipment_ids = [
                (0, 0, {
                    'planned_hours': s.e_planned_hours,
                    'hour_cost': s.e_hourly_cost,
                    'procurement_line_id': s.id,
                    })
                ]
