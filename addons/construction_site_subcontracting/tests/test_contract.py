# Copyright 2026 Dakai Soft SRL
# License OPL-1 (Odoo Proprietary License v1.0).
from unittest.mock import patch

from odoo.tests import tagged

from odoo.addons.project_cash_flow.tests.common_category import CashFlowCategoryCase


@tagged("post_install", "-at_install")
class TestSubcontractingContract(CashFlowCategoryCase):

    def test_contract_from_task_is_named(self):
        """Contractul generat din task are nume, iar PDF-ul atașat îl poartă."""
        self.task.partner_id = self.env["res.partner"].create({"name": "Subcontractor"})
        Report = type(self.env["ir.actions.report"])
        with patch.object(Report, "_render_qweb_pdf", return_value=(b"%PDF-1.4", "pdf")):
            self.task.action_create_contract()
        contract = self.task.contract_id
        self.assertTrue(contract.name)
        attachment = self.env["ir.attachment"].search([
            ("res_model", "=", "project.task"), ("res_id", "=", self.task.id),
        ])
        self.assertEqual(attachment.name, f"{contract.display_name}.pdf")
