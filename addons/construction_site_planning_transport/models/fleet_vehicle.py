# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import fields, models

DEFAULT_AVERAGE_SPEED = 50.0


class FleetVehicle(models.Model):
    _inherit = "fleet.vehicle"

    average_speed = fields.Float(
        string="Average Speed (km/h)",
        default=DEFAULT_AVERAGE_SPEED,
        help="Average speed used to convert planned kilometers into planned "
             "hours on the transport planning Gantt.",
    )
