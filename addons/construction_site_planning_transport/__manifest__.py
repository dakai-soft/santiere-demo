# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).
{
    "name": "Construction Site Planning - Transport",
    "summary": "Transport planning Gantt for construction sites",
    "description": """
Editable planning Gantt for the transport lines of construction tasks.

- start date = the planned date of the transport line, at 08:00
  (company timezone);
- end date = start date + planned hours, where the planned hours are
  computed as planned km / vehicle average speed (new field on the
  vehicle, defaults to 50 km/h);
- resizing the pill in the Gantt updates the planned kilometers;
- the transport lines also feed the combined planning overview.

Installed automatically when both Construction Site Resource Planning
and Construction Site Transport are installed.
""",
    "version": "19.0.0.0.2",
    "category": "Construction",
    "website": "https://dakai.ro",
    "author": "Dakai SOFT SRL",
    "maintainers": ["adrian-dks"],
    "license": "OPL-1",
    "installable": True,
    "auto_install": True,
    "depends": [
        "construction_site_planning",
        "construction_site_transport",
    ],
    "data": [
        "views/fleet_vehicle_views.xml",
        "views/project_task_transport_views.xml",
        "views/construction_resource_planning_views.xml",
    ],
}
