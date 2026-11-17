# -*- coding: utf-8 -*-
"""What the outline import writes, and what it does on a second run.

Re-importing is the point of the format -- the plan is revised in Excel and
loaded again -- so most of what is checked here is that the second import
updates what the first one wrote instead of adding to it.
"""

import base64
import datetime
import io

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

# Row 1 of an outline file is its header: the reader never reads it.
HEADER = ["Task", "Subtask", "Sectiune", "Denumire", "Cantitate"]


class TestOutlineImport(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Beneficiar SA'})
        cls.project = cls.env['project.project'].create({
            'name': 'Hala A',
            'is_construction_site': True,
            'partner_id': cls.partner.id,
        })
        cls.concrete = cls.env['product.product'].create({
            'name': 'Beton C25/30', 'type': 'consu', 'standard_price': 300,
        })
        cls.rebar = cls.env['product.product'].create({
            'name': 'Fier beton', 'type': 'consu', 'standard_price': 5,
        })

    def workbook(self, rows):
        """``rows`` as the base64 .xlsx an upload field would hold."""
        import openpyxl
        book = openpyxl.Workbook()
        sheet = book.active
        for row in rows:
            sheet.append(list(row))
        stream = io.BytesIO()
        book.save(stream)
        return base64.b64encode(stream.getvalue())

    def upload(self, record, rows):
        """Import the outline ``rows`` under the template's header row."""
        return self.upload_raw(record, [HEADER] + rows)

    def upload_raw(self, record, rows):
        """Import ``rows`` as given: a flat file carries its own header."""
        record.upload_materials_excel = self.workbook(rows)
        return record.import_xls()

    def products_of(self, task):
        return {
            line.product_id: line.planned_qty for line in task.task_product_ids
        }

    def task_named(self, name, parent=False):
        return self.env['project.task'].search([
            ('project_id', '=', self.project.id),
            ('parent_id', '=', parent and parent.id or False),
            ('name', '=', name),
        ], limit=1)

    # -- the shape of what is created ----------------------------------------

    def test_import_on_a_project_builds_the_tree_of_tasks(self):
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120],
            ['', '', 'Fier beton', 4500],
            ['', 'Cofraje'],
            ['', '', 'produse', 'Fier beton', 40],
            ['Structura'],
            ['', 'produse', 'Beton C25/30', 60],
        ])
        foundation = self.task_named('Fundatie')
        self.assertTrue(foundation)
        self.assertEqual(
            self.products_of(foundation),
            {self.concrete: 120.0, self.rebar: 4500.0},
        )
        formwork = self.task_named('Cofraje', foundation)
        self.assertTrue(formwork, "the indented task must become a sub-task")
        self.assertEqual(self.products_of(formwork), {self.rebar: 40.0})
        self.assertEqual(
            self.products_of(self.task_named('Structura')),
            {self.concrete: 60.0},
        )

    def test_the_customer_comes_from_the_project(self):
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 1],
        ])
        self.assertEqual(self.task_named('Fundatie').partner_id, self.partner)

    def test_a_product_listed_twice_is_planned_once_for_the_total(self):
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120],
            ['', '', 'Beton C25/30', 30],
        ])
        foundation = self.task_named('Fundatie')
        self.assertEqual(len(foundation.task_product_ids), 1)
        self.assertEqual(foundation.task_product_ids.planned_qty, 150.0)

    def test_the_same_product_reached_two_ways_lands_on_one_line(self):
        # One row matches exactly, the next only after folding.  Both are the
        # same product, so they belong to the same line and their quantities
        # add up -- which they only do if the accumulator keys on the id.
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120],
            ['', '', 'BETON C25/30', 10],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(len(line), 1)
        self.assertEqual(line.planned_qty, 130.0)

    def test_a_product_that_is_not_in_the_catalogue_is_refused(self):
        before = self.env['product.product'].search_count([])
        with self.assertRaises(ValidationError):
            self.upload(self.project, [
                ['Fundatie'], ['', 'produse', 'Aditiv plastifiant', 20],
            ])
        self.assertEqual(
            self.env['product.product'].search_count([]), before,
            "the import creates tasks, never resources",
        )

    def test_a_product_is_found_by_its_internal_reference(self):
        self.concrete.default_code = 'BET-2530'
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'BET-2530', 10],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.product_id,
            self.concrete,
        )

    def test_a_product_is_found_through_a_learned_mapping(self):
        self.env['construction.product.mapper'].create({
            'name': 'BETON C 25/30', 'product_id': self.concrete.id,
        })
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'BETON C 25/30', 10],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.product_id,
            self.concrete,
        )

    def test_columns_beyond_the_date_are_ignored(self):
        # A file written against the earlier template carried a description
        # after the date; it must still import, just without it.
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 10, 320, '2026-03-01', 'turnare'],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(line.planned_qty, 10.0)

    # -- the planned date ----------------------------------------------------

    def test_the_planned_date_of_a_line_is_imported(self):
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 10, 320, '2026-03-01'],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.planned_date,
            datetime.date(2026, 3, 1),
        )

    def test_a_planned_date_is_read_without_a_cost_beside_it(self):
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, '2026-03-01'],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(line.planned_date, datetime.date(2026, 3, 1))
        self.assertEqual(line.planned_qty, 10.0)

    def test_one_material_on_three_dates_is_three_lines(self):
        # The planned date is part of what identifies a plan: the same
        # material delivered three times is three expense items, not one
        # delivery of the total.
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120, 320, '2026-03-01'],
            ['', '', 'Beton C25/30', 40, 320, '2026-04-15'],
            ['', '', 'Beton C25/30', 60, 320, '2026-05-18'],
        ])
        lines = self.task_named('Fundatie').task_product_ids
        self.assertEqual(len(lines), 3)
        self.assertEqual(
            sorted(lines.mapped('planned_date')),
            [datetime.date(2026, 3, 1), datetime.date(2026, 4, 15),
             datetime.date(2026, 5, 18)],
        )
        self.assertEqual(sorted(lines.mapped('planned_qty')), [40.0, 60.0, 120.0])

    def test_re_importing_dated_lines_changes_nothing(self):
        rows = [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120, 320, '2026-03-01'],
            ['', '', 'Beton C25/30', 40, 320, '2026-04-15'],
        ]
        self.upload(self.project, rows)
        self.upload(self.project, rows)
        lines = self.task_named('Fundatie').task_product_ids
        self.assertEqual(len(lines), 2)
        self.assertEqual(sorted(lines.mapped('planned_qty')), [40.0, 120.0])

    def test_rows_on_the_same_date_are_one_plan(self):
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120, 320, '2026-03-01'],
            ['', '', 'Beton C25/30', 30, 320, '2026-03-01'],
        ])
        lines = self.task_named('Fundatie').task_product_ids
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines.planned_qty, 150.0)

    def test_another_date_plans_a_second_line(self):
        # Changing a date in the file is not moving the plan: the import
        # cannot tell "I moved the delivery" from "I added one", and the
        # reading that loses nothing is the second.
        rows = [['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 320,
                               '2026-03-01']]
        self.upload(self.project, rows)
        rows[1][-1] = '2026-04-15'
        self.upload(self.project, rows)
        lines = self.task_named('Fundatie').task_product_ids
        self.assertEqual(len(lines), 2)
        self.assertEqual(
            sorted(lines.mapped('planned_date')),
            [datetime.date(2026, 3, 1), datetime.date(2026, 4, 15)],
        )

    def test_a_line_takes_its_planned_date_from_the_task(self):
        # An empty date column is not a date of nothing: the line is planned on
        # the task's day, as when it is added by hand on the form, and so is
        # its cost in the cash flow -- not on the day of the import.
        task = self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
            'planned_date_begin': '2027-03-02 10:00:00',
            'date_deadline': '2027-03-20 10:00:00',
        })
        # The block alone on its row: "produse | Beton | 10" starting in column
        # A is also a flat row (product | task | qty), and is read as one.
        self.upload(task, [['produse'], ['', 'Beton C25/30', 10]])
        line = task.task_product_ids
        self.assertEqual(line.planned_date, datetime.date(2027, 3, 2))
        self.assertEqual(line.budget_line_id.date, datetime.date(2027, 3, 2))

    def test_an_empty_date_column_leaves_the_stored_date_alone(self):
        # An empty cell says nothing about dates, so it revises the line that
        # is there instead of planning a second one.
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 10, 320, '2026-03-01'],
        ])
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 25, 320],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(len(line), 1)
        self.assertEqual(line.planned_qty, 25.0)
        self.assertEqual(line.planned_date, datetime.date(2026, 3, 1))

    # -- not creating what is already there -----------------------------------

    def test_a_name_is_matched_regardless_of_case_and_diacritics(self):
        self.concrete.name = 'Beton C25/30 armătură'
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'BETON C25/30 ARMATURA', 10],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.product_id,
            self.concrete,
            "Postgres folds neither case nor diacritics, so the import does",
        )

    def test_a_longer_name_is_not_matched(self):
        # =ilike, not ilike: the pattern must cover the whole value, so
        # "Beton" never reaches "Beton C25/30".
        self.env['product.product'].create({
            'name': 'Beton', 'type': 'consu',
        })
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'beton', 10],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.product_id.name,
            'Beton',
        )

    def test_two_names_that_fold_alike_are_refused(self):
        self.env['product.product'].create({
            'name': 'Caramida', 'type': 'consu',
        })
        self.env['product.product'].create({
            'name': 'Cărămidă', 'type': 'consu',
        })
        with self.assertRaises(ValidationError):
            self.upload(self.project, [
                ['Fundatie'], ['', 'produse', 'caramida', 500],
            ])

    def test_an_exact_name_wins_over_an_ambiguity(self):
        self.env['product.product'].create({
            'name': 'Caramida', 'type': 'consu',
        })
        self.env['product.product'].create({
            'name': 'Cărămidă', 'type': 'consu',
        })
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Caramida', 500],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.product_id.name,
            'Caramida',
        )

    def test_a_task_is_matched_regardless_of_diacritics(self):
        existing = self.env['project.task'].create({
            'name': 'Fundație radier', 'project_id': self.project.id,
        })
        self.upload(self.project, [
            ['Fundatie radier'], ['', 'produse', 'Beton C25/30', 10],
        ])
        self.assertEqual(existing.task_product_ids.planned_qty, 10.0)

    def test_the_deadline_next_to_a_task_is_imported(self):
        self.upload(self.project, [
            ['Fundatie', '2026-06-30'], ['', 'produse', 'Beton C25/30', 10],
        ])
        task = self.task_named('Fundatie')
        self.assertTrue(task.date_deadline)
        self.assertEqual(str(task.date_deadline)[:10], '2026-06-30')

    def test_a_revised_deadline_reaches_a_task_that_already_existed(self):
        task = self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
        })
        self.upload(self.project, [
            ['Fundatie', '2026-06-30'], ['', 'produse', 'Beton C25/30', 10],
        ])
        self.assertEqual(str(task.date_deadline)[:10], '2026-06-30')

    def test_a_name_next_to_a_task_is_still_a_subtask(self):
        self.upload(self.project, [
            ['Fundatie', 'Cofraje'], ['', '', 'produse', 'Beton C25/30', 10],
        ])
        self.assertTrue(self.task_named('Cofraje', self.task_named('Fundatie')))

    def test_a_resource_without_a_name_is_refused(self):
        # An empty name must never fall on a product without internal
        # reference: Odoo reads default_code = '' as "not set".
        self.env['product.product'].create({'name': 'Fara referinta'})
        with self.assertRaisesRegex(ValidationError, 'needs a name'):
            self.upload(self.project, [['Fundatie'], ['', 'produse', '', 10]])
        with self.assertRaisesRegex(ValidationError, 'needs a name'):
            self.upload(self.project, [
                ['Fundatie'], ['', 'produse', 'Beton C25/30', 1], ['', '', '', 10],
            ])

    def test_an_empty_name_never_matches(self):
        self.env['product.product'].create({'name': 'Fara referinta'})
        self.assertFalse(self.project._import_match(
            'product.product', ('default_code', 'name'), ''))

    def test_an_employee_is_matched_by_pin(self):
        if 'employee' not in self.project._import_sections():
            self.skipTest('the manpower plan module is not installed')
        employee = self.env['hr.employee'].create({'name': 'Ion Popescu'})
        employee.sudo().pin = '4711'
        self.upload(self.project, [
            ['Fundatie'], ['', 'angajati', '4711', 8, 26],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_employee_ids.employee_id, employee)

    def test_a_product_is_matched_regardless_of_case(self):
        before = self.env['product.product'].search_count([])
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'beton c25/30', 10],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.product_id,
            self.concrete,
        )
        self.assertEqual(
            self.env['product.product'].search_count([]), before,
            "a name that only differs in case must not create a second product",
        )

    def test_an_archived_product_is_reported_not_duplicated(self):
        self.rebar.action_archive()
        with self.assertRaises(ValidationError):
            self.upload(self.project, [
                ['Fundatie'], ['', 'produse', 'Fier beton', 40],
            ])

    def test_the_flat_template_matches_the_same_way(self):
        self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
        })
        before = self.env['product.product'].search_count([])
        self.upload_raw(self.project, [
            ['Produs', 'Task', 'Cantitate'],
            ['BETON C25/30', 'Fundatie', 120],
        ])
        self.assertEqual(
            self.products_of(self.task_named('Fundatie')),
            {self.concrete: 120.0},
        )
        self.assertEqual(
            self.env['product.product'].search_count([]), before,
            "the flat file must use the same lookup as the outline one",
        )

    def test_a_product_is_matched_by_a_learned_mapping_on_the_flat_path(self):
        self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
        })
        self.env['construction.product.mapper'].create({
            'name': 'BETON GATA PREPARAT', 'product_id': self.concrete.id,
        })
        before = self.env['product.product'].search_count([])
        self.upload_raw(self.project, [
            ['Produs', 'Task', 'Cantitate'],
            ['BETON GATA PREPARAT', 'Fundatie', 15],
        ])
        self.assertEqual(
            self.products_of(self.task_named('Fundatie')),
            {self.concrete: 15.0},
        )
        self.assertEqual(self.env['product.product'].search_count([]), before)

    # -- importing the same file again ----------------------------------------

    def test_a_second_import_updates_and_does_not_duplicate(self):
        rows = [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120],
            ['', 'Cofraje'],
            ['', '', 'produse', 'Fier beton', 40],
        ]
        self.upload(self.project, rows)
        self.upload(self.project, rows)
        foundation = self.task_named('Fundatie')
        self.assertEqual(len(foundation.task_product_ids), 1)
        self.assertEqual(foundation.task_product_ids.planned_qty, 120.0)
        self.assertEqual(
            len(self.env['project.task'].search([
                ('project_id', '=', self.project.id), ('name', '=', 'Cofraje'),
            ])),
            1,
            "re-importing must find the sub-task by name, not create it again",
        )

    def test_a_revised_quantity_replaces_the_planned_one(self):
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 120],
        ])
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 150],
        ])
        self.assertEqual(
            self.task_named('Fundatie').task_product_ids.planned_qty, 150.0
        )

    def test_a_task_is_matched_by_its_internal_reference_too(self):
        existing = self.env['project.task'].create({
            'name': 'Fundatie radier',
            'reference': 'F-01',
            'project_id': self.project.id,
        })
        self.upload(self.project, [['F-01'], ['', 'produse', 'Beton C25/30', 10]])
        self.assertEqual(existing.task_product_ids.planned_qty, 10.0)

    # -- costs ---------------------------------------------------------------

    def test_the_planned_cost_is_kept_when_the_project_plans_prices(self):
        self.project.task_edit_price = True
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 320],
        ])
        line = self.task_named('Fundatie').task_product_ids
        # The file carries a unit cost; the total computes itself from it and
        # is booked as an expense, so the plan is negative.
        self.assertEqual(line.planned_cost_unit, 320.0)
        self.assertEqual(line.material_planned_cost, -3200.0)

    def test_the_planned_cost_is_kept_without_edit_prices_too(self):
        # The project not planning prices per task decides who may type one on
        # the form, not whether the plan may name one.
        self.project.task_edit_price = False
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 320],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(line.planned_cost_unit, 320.0)
        self.assertEqual(line.material_planned_cost, -3200.0)

    def test_an_empty_cost_is_left_to_the_product(self):
        self.project.task_edit_price = False
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(line.planned_cost_unit, 300.0)
        self.assertEqual(line.material_planned_cost, -3000.0)

    def test_a_cost_of_zero_is_left_to_the_product(self):
        self.project.task_edit_price = False
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 0],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertFalse(line.unit_cost_override)
        self.assertEqual(line.planned_cost_unit, 300.0)

    def test_a_revised_cost_replaces_the_planned_one(self):
        self.project.task_edit_price = False
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 320],
        ])
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 275],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(len(line), 1)
        self.assertEqual(line.planned_cost_unit, 275.0)

    def test_a_cost_that_is_no_longer_named_goes_back_to_the_product(self):
        self.project.task_edit_price = False
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 320],
        ])
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 0],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertFalse(line.unit_cost_override)
        self.assertEqual(line.planned_cost_unit, 300.0)

    def test_an_emptied_cost_column_goes_back_to_the_product_too(self):
        self.project.task_edit_price = False
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10, 320],
        ])
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 10],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(line.planned_cost_unit, 300.0)

    # -- seeing what was imported ---------------------------------------------

    def test_the_imported_block_is_made_visible(self):
        # Each block on the task form is behind a tick of its own, so an import
        # into an unticked one would draw nothing at all.
        self.upload(self.project, [
            ['Fundatie'], ['', 'produse', 'Beton C25/30', 120],
        ])
        self.assertTrue(self.task_named('Fundatie').product_ok)

    def test_a_task_that_received_nothing_is_left_alone(self):
        self.upload(self.project, [
            ['Fundatie'],
            ['', 'produse', 'Beton C25/30', 120],
            ['Structura'],
        ])
        self.assertTrue(self.task_named('Fundatie').product_ok)
        self.assertFalse(
            self.task_named('Structura').product_ok,
            "a task the file only named must not have blocks switched on",
        )

    def test_the_flat_template_also_reveals_what_it_imported(self):
        task = self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
        })
        self.upload_raw(task, [
            ['Produs', 'Task', 'Cantitate'],
            ['Beton C25/30', '', 120],
        ])
        self.assertTrue(task.product_ok)

    # -- importing on a single task -------------------------------------------

    def test_import_on_a_task_plans_it_and_its_subtasks(self):
        task = self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
        })
        self.upload(task, [
            ['produse', 'Beton C25/30', 120],
            ['Cofraje'],
            ['', 'produse', 'Fier beton', 40],
        ])
        self.assertEqual(self.products_of(task), {self.concrete: 120.0})
        self.assertEqual(
            self.products_of(self.task_named('Cofraje', task)),
            {self.rebar: 40.0},
        )

    def test_a_block_before_any_task_is_refused_on_a_project(self):
        with self.assertRaises(ValidationError):
            self.upload(self.project, [['produse', 'Beton C25/30', 120]])

    def test_an_empty_upload_is_refused(self):
        with self.assertRaises(ValidationError):
            self.project.import_xls()

    # -- the flat template still works ----------------------------------------

    def test_the_flat_template_still_imports_on_a_project(self):
        self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
        })
        self.upload_raw(self.project, [
            ['Produs', 'Task', 'Cantitate'],
            ['Beton C25/30', 'Fundatie', 120],
            ['Fier beton', 'Fundatie', 40],
        ])
        self.assertEqual(
            self.products_of(self.task_named('Fundatie')),
            {self.concrete: 120.0, self.rebar: 40.0},
        )

    def test_the_flat_template_still_imports_on_a_task(self):
        task = self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
        })
        self.upload_raw(task, [
            ['Produs', 'Task', 'Cantitate'],
            ['Beton C25/30', '', 120],
        ])
        self.assertEqual(self.products_of(task), {self.concrete: 120.0})

    def test_the_flat_template_plans_on_the_task_day(self):
        # The flat file has no date column: its lines are planned on the
        # task's day, not on the day of the import.
        self.env['project.task'].create({
            'name': 'Fundatie', 'project_id': self.project.id,
            'planned_date_begin': '2027-03-02 10:00:00',
            'date_deadline': '2027-03-20 10:00:00',
        })
        self.upload_raw(self.project, [
            ['Produs', 'Task', 'Cantitate'],
            ['Beton C25/30', 'Fundatie', 120],
        ])
        line = self.task_named('Fundatie').task_product_ids
        self.assertEqual(line.planned_date, datetime.date(2027, 3, 2))
        self.assertEqual(line.budget_line_id.date, datetime.date(2027, 3, 2))

    # -- the example file -----------------------------------------------------

    def test_a_block_no_module_plans_is_reported(self):
        if 'transport' in self.project._import_sections():
            self.skipTest('the transport plan module is installed')
        with self.assertRaises(ValidationError):
            self.upload(self.project, [
                ['Fundatie'], ['', 'transport', 'Basculanta', 300, 2.5],
            ])
