# -*- coding: utf-8 -*-
# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from datetime import date, timedelta

from odoo.tests import TransactionCase


class TestTransportPlanning(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        # Deterministic timezone so 08:00 local == 08:00 UTC in assertions.
        cls.company.partner_id.tz = "UTC"
        cls.env.user.tz = "UTC"
        cls.currency = cls.company.currency_id
        cls.project = cls.env["project.project"].create({"name": "Test Project"})
        cls.task = cls.env["project.task"].create({
            "name": "Test Task",
            "project_id": cls.project.id,
        })
        cls.vehicle_brand = cls.env["fleet.vehicle.model.brand"].create(
            {"name": "Test Brand"}
        )
        cls.vehicle_model = cls.env["fleet.vehicle.model"].create({
            "name": "Test Vehicle Model",
            "brand_id": cls.vehicle_brand.id,
        })
        cls.vehicle = cls.env["fleet.vehicle"].create({
            "name": "Test Vehicle",
            "model_id": cls.vehicle_model.id,
            "company_id": cls.company.id,
            "sale_km_price": 2.5,
            "currency_id": cls.currency.id,
        })

    def _create_line(self, **values):
        values = dict({
            "task_id": self.task.id,
            "transport_id": self.vehicle.id,
            "planned_date": date(2026, 7, 6),
            "planned_kms": 100.0,
            "analytic_account_line_id": 1,
        }, **values)
        return self.env["project.task.transport"].create(values)

    def test_hours_from_kms(self):
        line = self._create_line()
        # Default average speed is 50 km/h -> 100 km = 2 hours.
        self.assertEqual(line.planned_hours, 2.0)
        self.assertEqual(
            line.planned_date_end - line.planned_date_start,
            timedelta(hours=2),
        )
        # Changing the vehicle average speed reschedules the line.
        self.vehicle.average_speed = 40.0
        self.assertEqual(line.planned_hours, 2.5)
        self.assertEqual(
            line.planned_date_end - line.planned_date_start,
            timedelta(hours=2.5),
        )

    def test_gantt_resize_updates_kms(self):
        self.vehicle.average_speed = 40.0
        line = self._create_line()
        line.write({
            "planned_date_end": line.planned_date_start + timedelta(hours=4),
        })
        # 4 hours at 40 km/h -> 160 planned km.
        self.assertEqual(line.planned_kms, 160.0)

    def test_resource_planning_overview(self):
        line = self._create_line()
        self.env.flush_all()
        row = self.env["construction.resource.planning"].search([
            ("task_id", "=", self.task.id),
            ("resource_type", "=", "transport"),
        ])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.vehicle_id, self.vehicle)
        self.assertEqual(row.planned_hours, 2.0)
        self.assertEqual(row.date_start, line.planned_date_start)
        action = row.action_open_source()
        self.assertEqual(action["res_model"], "project.task.transport")
        self.assertEqual(action["res_id"], line.id)
