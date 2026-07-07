# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo.tests import TransactionCase


class TestResourcePlanningOverview(TransactionCase):
    """The overview content itself is tested in each resource planning
    bridge module; here we only check that the dynamically built SQL view
    is functional whatever the installed bridge modules are."""

    def test_overview_view_is_functional(self):
        planning = self.env["construction.resource.planning"]
        planning.search([], limit=1)
        planning.search_count([("resource_type", "=", "equipment")])
