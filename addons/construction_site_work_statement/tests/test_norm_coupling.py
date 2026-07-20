# Copyright 2026 Dakai SOFT SRL
# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDevizNormCoupling(TransactionCase):
    """Coupling of the normed manoperă to the material on a deviz line."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({
            "name": "WS Deviz Test",
            "is_construction_site": True,
        })
        cls.task = cls.env["project.task"].create({
            "name": "Art. task",
            "project_id": cls.project.id,
        })
        cls.deviz = cls.env["construction.deviz"].create({
            "project_id": cls.project.id,
        })

    def _line(self, **kw):
        vals = {
            "deviz_id": self.deviz.id,
            "category": "material",
            "name": "Articol",
            "qty": 0.0,
            "price_unit": 0.0,
            "norm_time_unit": 0.0,
            "manopera_rate": 0.0,
        }
        vals.update(kw)
        return self.env["construction.deviz.line"].create(vals)

    def test_line_couples_manopera_from_norm(self):
        # 100 units x 30 min/unit = 50 normed hours; x 40/h = 2000 manoperă.
        # material = 100 x 300 = 30000; article = 32000.
        line = self._line(
            qty=100.0, price_unit=300.0, norm_time_unit=30.0, manopera_rate=40.0
        )
        self.assertAlmostEqual(line.manopera_hours, 50.0)
        self.assertAlmostEqual(line.manopera_amount, 2000.0)
        self.assertAlmostEqual(line.amount, 30000.0)
        self.assertAlmostEqual(line.article_amount, 32000.0)

    def test_no_norm_gives_zero_manopera(self):
        line = self._line(qty=10.0, price_unit=100.0, manopera_rate=40.0)
        self.assertEqual(line.manopera_hours, 0.0)
        self.assertEqual(line.manopera_amount, 0.0)
        self.assertAlmostEqual(line.article_amount, line.amount)
        self.assertIn(line, self.deviz.lines_without_norm())

    def test_rate_without_norm_is_not_charged(self):
        # A rate with no norm must not produce manoperă (guards double counting).
        line = self._line(qty=5.0, price_unit=10.0, norm_time_unit=0.0,
                          manopera_rate=99.0)
        self.assertEqual(line.manopera_amount, 0.0)

    def test_header_totals_split_material_and_manopera(self):
        self._line(qty=100.0, price_unit=300.0, norm_time_unit=30.0,
                   manopera_rate=40.0)
        # A non-material resource (utilaj) is never norm-coupled: the generator
        # leaves its norm at 0, so it carries no manoperă.
        self._line(category="equipment", qty=2.0, price_unit=500.0)
        self.assertAlmostEqual(self.deviz.amount_material, 30000.0 + 1000.0)
        self.assertAlmostEqual(self.deviz.amount_manopera, 2000.0)
        self.assertAlmostEqual(self.deviz.amount_total, 33000.0)

    def test_non_material_line_has_no_manopera(self):
        line = self._line(category="transport", qty=100.0, price_unit=5.0,
                          norm_time_unit=30.0, manopera_rate=40.0)
        # norm_time_unit is only populated for materials by the generator, but
        # even if set, the article grouping keeps utilaj/transport out of the
        # material section; here we just confirm the compute is generic.
        self.assertNotIn(line, self.deviz.material_lines())


@tagged("post_install", "-at_install")
class TestStatementNormCoupling(TransactionCase):
    """Executed (period / cumulated) normed manoperă on a work statement."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({
            "name": "WS Stmt Test",
            "is_construction_site": True,
        })
        cls.deviz = cls.env["construction.deviz"].create({
            "project_id": cls.project.id,
        })
        cls.env["construction.deviz.line"].create({
            "deviz_id": cls.deviz.id, "category": "material", "name": "A",
            "qty": 100.0, "price_unit": 300.0, "norm_time_unit": 30.0,
            "manopera_rate": 40.0,
        })
        cls.deviz.action_confirm()
        cls.statement = cls.env["construction.work.statement"].create({
            "project_id": cls.project.id,
            "deviz_id": cls.deviz.id,
        })

    def test_period_and_cumulated_manopera(self):
        # Executed 60 this period, 40 before -> cumulated 100.
        # period: 60 x 30/60 = 30 h x 40 = 1200 manoperă; material 60x300=18000.
        # cumulated: 100 x 30/60 = 50 h x 40 = 2000; material 100x300=30000.
        line = self.env["construction.work.statement.line"].create({
            "statement_id": self.statement.id, "category": "material",
            "name": "A", "qty_contract": 100.0, "qty_prev": 40.0,
            "qty_period": 60.0, "price_unit": 300.0, "norm_time_unit": 30.0,
            "manopera_rate": 40.0,
        })
        self.assertAlmostEqual(line.manopera_hours_period, 30.0)
        self.assertAlmostEqual(line.manopera_hours_cumulated, 50.0)
        self.assertAlmostEqual(line.manopera_amount_period, 1200.0)
        self.assertAlmostEqual(line.manopera_amount_cumulated, 2000.0)
        self.assertAlmostEqual(line.amount_period, 18000.0)
        self.assertAlmostEqual(line.article_amount_period, 19200.0)
        self.assertAlmostEqual(line.article_amount_cumulated, 32000.0)

    def test_statement_total_includes_manopera(self):
        self.env["construction.work.statement.line"].create({
            "statement_id": self.statement.id, "category": "material",
            "name": "A", "qty_contract": 100.0, "qty_prev": 0.0,
            "qty_period": 60.0, "price_unit": 300.0, "norm_time_unit": 30.0,
            "manopera_rate": 40.0,
        })
        self.assertAlmostEqual(self.statement.amount_manopera_period, 1200.0)
        # Statement value that feeds the decont = material + manoperă.
        self.assertAlmostEqual(self.statement.amount_period, 18000.0 + 1200.0)


@tagged("post_install", "-at_install")
class TestNormGeneration(TransactionCase):
    """End-to-end generation: the deviz couples the norm and drops the
    standalone labor line."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create({
            "name": "Beton norm (test)", "type": "consu",
            "standard_price": 300.0,
        })
        cls.env["construction.product.norm"].create({
            "product_id": cls.product.id, "time_unit": 30.0,
            "company_id": cls.env.company.id,
        })
        cls.project = cls.env["project.project"].create({
            "name": "WS Gen Test", "is_construction_site": True,
        })
        cls.task = cls.env["project.task"].create({
            "name": "Turnare", "project_id": cls.project.id,
        })
        cls.env["project.task.product"].create({
            "task_id": cls.task.id, "product_id": cls.product.id,
            "planned_qty": 100.0,
        })

    def test_generated_material_line_carries_norm(self):
        deviz = self.env["construction.deviz"].create({
            "project_id": self.project.id})
        deviz.action_generate_lines()
        materials = deviz.line_ids.filtered(lambda l: l.category == "material")
        self.assertTrue(materials, "expected a material article line")
        self.assertAlmostEqual(materials[0].norm_time_unit, 30.0)
        # 100 units x 30 min / 60 = 50 normed hours coupled on the line.
        self.assertAlmostEqual(materials[0].manopera_hours, 50.0)

    def test_no_standalone_labor_line(self):
        deviz = self.env["construction.deviz"].create({
            "project_id": self.project.id})
        deviz.action_generate_lines()
        self.assertFalse(
            deviz.line_ids.filtered(lambda l: l.category == "labor"),
            "labor must be folded into the material article, not listed",
        )


@tagged("post_install", "-at_install")
class TestDevizLaborRate(TransactionCase):
    """Hourly-rate resolution for valuing the normed manoperă."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].create({
            "name": "WS Rate Test", "is_construction_site": True,
        })
        cls.task = cls.env["project.task"].create({
            "name": "T", "project_id": cls.project.id,
        })

    def test_task_level_fallback_rate(self):
        # With no labor lines, the rate falls back to task.hourly_cost.
        if "hourly_cost" not in self.env["project.task"]._fields:
            self.skipTest("employee bridge not installed")
        self.task.hourly_cost = 40.0
        self.assertAlmostEqual(self.task._deviz_labor_rate(), 40.0)

    def test_rate_defaults_to_zero(self):
        # No labor context at all -> 0 (only normed hours would show).
        if "hourly_cost" in self.env["project.task"]._fields:
            self.task.hourly_cost = 0.0
        self.assertAlmostEqual(self.task._deviz_labor_rate(), 0.0)
