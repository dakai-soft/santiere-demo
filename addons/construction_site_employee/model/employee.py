from odoo import fields, models, _

class HeEmployee(models.Model):

    _inherit = "hr.employee"

    # Any field that only exists on hr.employee (i.e. not on hr.employee.public)
    # must carry groups="hr.group_hr_user", as stated in the hr.employee class
    # docstring in addons/hr. Users without read access on hr.employee (anybody
    # outside hr.group_hr_user / base.group_system) read employees through the
    # hr.employee.public fallback in hr.employee.fetch(), and the prefetch pulls
    # in every field they are allowed to access. A field missing from
    # hr.employee.public then makes _check_private_fields() raise
    # "The fields ... are not available for employee public profiles.", which
    # broke the employee attendance wizard for construction site executors.
    sale_hour_price = fields.Float(groups="hr.group_hr_user")
