# -*- coding: utf-8 -*-
"""The outline is read off the indentation, so the shapes it takes are tested
here on plain rows -- no database involved."""

import datetime

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

from ..models.outline_reader import (
    FIRST_FREE_COLUMN,
    build_section_aliases,
    is_outline,
    item_cell,
    parse_outline,
)

ALL_SECTIONS = ("product", "employee", "equipment", "subcontracting",
                "transport")
# Row 1 of a file is its header: the reader never reads it.
HEADER = ["Task", "Subtask", "Sectiune", "Denumire", "Cantitate"]


class TestOutlineReader(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.aliases = build_section_aliases(ALL_SECTIONS)

    def parse(self, rows):
        return parse_outline([HEADER] + rows, self.aliases)

    def test_column_of_a_row_is_its_depth(self):
        tasks, sections = self.parse([
            ["Fundatie"],
            ["", "produse", "Beton", 120, 310],
            ["", "", "Fier", 4500, 5.2],
            ["", "Cofraje"],
            ["", "", "produse", "Panel", 40, 95],
            ["Structura"],
        ])
        self.assertEqual([task["name"] for task in tasks],
                         ["Fundatie", "Structura"])
        self.assertFalse(sections)
        foundation = tasks[0]
        self.assertEqual([item["name"] for item in foundation["sections"][0]["items"]],
                         ["Beton", "Fier"])
        formwork = foundation["children"][0]
        self.assertEqual(formwork["name"], "Cofraje")
        self.assertEqual(formwork["sections"][0]["items"][0]["name"], "Panel")

    def test_a_block_at_the_indentation_of_a_subtask_belongs_to_its_parent(self):
        tasks, _sections = self.parse([
            ["Fundatie"],
            ["", "Cofraje"],
            ["", "", "produse", "Panel", 40],
            ["", "produse", "Beton", 120],
        ])
        foundation = tasks[0]
        self.assertEqual(len(foundation["sections"]), 1)
        self.assertEqual(foundation["sections"][0]["items"][0]["name"], "Beton")
        self.assertEqual(
            foundation["children"][0]["sections"][0]["items"][0]["name"], "Panel"
        )

    def test_a_task_and_its_block_fit_on_one_row(self):
        tasks, _sections = self.parse([["Fundatie", "produse", "Beton", 10, 300]])
        item = tasks[0]["sections"][0]["items"][0]
        self.assertEqual((item["name"], item["qty"], item["cost"]),
                         ("Beton", 10.0, 300.0))

    def test_blocks_before_any_task_are_returned_apart(self):
        tasks, sections = self.parse([
            ["produse", "Beton", 10, 300],
            ["", "Fier", 5, 20],
        ])
        self.assertFalse(tasks)
        self.assertEqual([item["name"] for item in sections[0]["items"]],
                         ["Beton", "Fier"])

    def test_the_task_keyword_names_a_task_after_a_block_of_the_same_name(self):
        tasks, _sections = self.parse([["Task", "Produse"]])
        self.assertEqual(tasks[0]["name"], "Produse")
        self.assertFalse(tasks[0]["sections"])

    def test_a_legend_row_is_not_data(self):
        tasks, _sections = self.parse([
            ["Task", "Name", "Quantity", "Unit cost"],
            ["Fundatie"],
        ])
        self.assertEqual([task["name"] for task in tasks], ["Fundatie"])

    def test_a_lone_task_cell_is_a_task_called_task(self):
        # The example in the specification names its task "task", so a single
        # cell must stay data even though the word also marks a task row.
        tasks, _sections = self.parse([["task"], ["", "produse", "Beton", 1]])
        self.assertEqual(tasks[0]["name"], "task")
        self.assertEqual(tasks[0]["sections"][0]["items"][0]["name"], "Beton")

    def test_a_second_task_can_carry_its_subtask_on_the_same_row(self):
        tasks, _sections = self.parse([["task2", "task"]])
        self.assertEqual(tasks[0]["name"], "task2")
        self.assertEqual([child["name"] for child in tasks[0]["children"]],
                         ["task"])

    def test_a_resource_is_four_columns_and_no_more(self):
        tasks, _sections = self.parse([
            ["Fundatie"],
            ["", "produse", "Beton", 10, 300, "2026-05-04", "turnare"],
        ])
        item = tasks[0]["sections"][0]["items"][0]
        self.assertEqual(
            (item["name"], item["qty"], item["cost"], item["date"]),
            ("Beton", 10.0, 300.0, datetime.date(2026, 5, 4)),
        )
        self.assertEqual(
            set(item) - {"row"},
            {"name", "qty", "cost", "has_cost", "date", "has_date",
             "cells", "name_column"},
        )

    def test_an_empty_name_does_not_shift_the_columns(self):
        tasks, _sections = self.parse([
            ["Fundatie"],
            ["", "angajati", "", 120, 45, "2026-05-04"],
            ["", "", "", 30, 40],
        ])
        items = tasks[0]["sections"][0]["items"]
        self.assertEqual(
            [(item["name"], item["qty"], item["cost"]) for item in items],
            [("", 120.0, 45.0), ("", 30.0, 40.0)],
        )
        self.assertEqual(items[0]["date"], datetime.date(2026, 5, 4))

    def test_the_row_is_kept_whole_for_a_column_of_one_s_own(self):
        # A module adding a column reads it off the item with item_cell, so
        # the reader does not have to know what that column means.
        tasks, _sections = self.parse([
            ["Fundatie"],
            ["", "produse", "  Beton  ", 10, 300, "2026-05-04", "  radier  "],
        ])
        item = tasks[0]["sections"][0]["items"][0]
        # The name is trimmed before it is looked up; a column of one's own
        # is not, because it may be what tells two plans apart.
        self.assertEqual(item["name"], "Beton")
        self.assertEqual(item_cell(item, FIRST_FREE_COLUMN), "  radier  ")
        self.assertEqual(item_cell(item, FIRST_FREE_COLUMN + 1), "")

    def test_a_column_of_one_s_own_reads_the_same_from_a_deeper_block(self):
        tasks, _sections = self.parse([
            ["Fundatie"],
            ["", "Cofraje"],
            ["", "", "produse", "Panel", 40, 95, "2026-05-04", "etaj 1"],
        ])
        item = tasks[0]["children"][0]["sections"][0]["items"][0]
        self.assertEqual(item_cell(item, FIRST_FREE_COLUMN), "etaj 1")

    def test_a_date_written_as_an_excel_date_is_read(self):
        tasks, _sections = self.parse([
            ["Fundatie"],
            ["", "produse", "Beton", 10, 300, datetime.datetime(2026, 5, 4)],
        ])
        self.assertEqual(
            tasks[0]["sections"][0]["items"][0]["date"], datetime.date(2026, 5, 4)
        )

    def test_a_date_where_the_cost_is_expected_is_read_as_the_date(self):
        # Planning a date but no cost leaves the cost cell empty, and a file
        # typed that way shifts by one column.  A cost never looks like a date,
        # so the shift can be undone rather than reported.
        tasks, _sections = self.parse([
            ["Fundatie"], ["", "produse", "Beton", 10, "2026-05-04"],
        ])
        item = tasks[0]["sections"][0]["items"][0]
        self.assertEqual(item["date"], datetime.date(2026, 5, 4))
        self.assertFalse(item["has_cost"])

    def test_a_missing_date_is_not_an_empty_date(self):
        tasks, _sections = self.parse([
            ["Fundatie"], ["", "produse", "Beton", 10, 300],
        ])
        self.assertFalse(tasks[0]["sections"][0]["items"][0]["has_date"])

    def test_a_date_that_is_not_a_date_names_its_row(self):
        with self.assertRaises(ValidationError) as caught:
            self.parse([["Fundatie"], ["", "produse", "Beton", 10, 300, "maine"]])
        self.assertIn("3", str(caught.exception))

    def test_a_missing_cost_names_no_price(self):
        tasks, _sections = self.parse([["Fundatie"], ["", "produse", "Beton", 10]])
        self.assertFalse(tasks[0]["sections"][0]["items"][0]["has_cost"])

    def test_a_cost_of_zero_names_no_price_either(self):
        tasks, _sections = self.parse([
            ["Fundatie"], ["", "produse", "Beton", 10, 0],
        ])
        self.assertFalse(tasks[0]["sections"][0]["items"][0]["has_cost"])

    def test_a_block_no_module_plans_is_reported(self):
        with self.assertRaises(ValidationError):
            parse_outline(
                [HEADER, ["Fundatie"], ["", "transport", "Camion", 10]],
                build_section_aliases(("product",)),
            )

    def test_a_quantity_that_is_not_a_number_names_its_row(self):
        with self.assertRaises(ValidationError) as caught:
            self.parse([["Fundatie"], ["", "produse", "Beton", "zece"]])
        self.assertIn("3", str(caught.exception))

    def test_an_empty_sheet_is_reported(self):
        with self.assertRaises(ValidationError):
            self.parse([[""], ["", ""]])

    def test_the_flat_template_is_not_read_as_an_outline(self):
        self.assertFalse(is_outline([
            ["Produs", "Task", "Cantitate", "UM"],
            ["Beton", "Fundatie", 120, "mc"],
        ]))

    def test_a_flat_task_named_like_a_block_is_not_read_as_an_outline(self):
        # "Materiale" in the task column is a task, not the products block: the
        # cell after it holds a quantity, which a block never does.
        self.assertFalse(is_outline([
            ["Produs", "Task", "Cantitate"],
            ["Beton", "Materiale", 120],
        ]))

    def test_an_indented_sheet_is_read_as_an_outline(self):
        self.assertTrue(is_outline([["Fundatie"], ["", "produse", "Beton", 1]]))
