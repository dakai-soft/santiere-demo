# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError
import base64
from docx import Document
from io import BytesIO

DOCX_MIMETYPE = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


class TestOpisFixes(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env['project.project'].create({'name': 'Test Project'})
        cls.task = cls.env['project.task'].create({
            'name': 'Test Task',
            'project_id': cls.project.id,
        })

    def create_docx_attachment(self, name, variables=None):
        doc = Document()
        for var in variables or []:
            doc.add_paragraph(f"{{{{{var}}}}}")
        stream = BytesIO()
        doc.save(stream)
        stream.seek(0)
        return self.env['ir.attachment'].create({
            'name': name,
            'datas': base64.b64encode(stream.read()),
            'mimetype': DOCX_MIMETYPE,
        })

    def test_template_write_attachments(self):
        """Adding attachments to an EXISTING template must work and must
        keep the reverse link on the attachment."""
        first = self.create_docx_attachment('first.docx')
        template = self.env['document.template'].create({
            'name': 'Template',
            'attachment_ids': [(6, 0, [first.id])],
        })
        self.assertEqual(first.document_template_id, template)

        second = self.create_docx_attachment('second.docx')
        template.write({'attachment_ids': [(4, second.id)]})
        self.assertIn(second, template.attachment_ids)
        self.assertEqual(second.document_template_id, template)

        invalid = self.env['ir.attachment'].create({
            'name': 'invalid.txt',
            'datas': base64.b64encode(b'hello'),
            'mimetype': 'text/plain',
        })
        with self.assertRaises(ValidationError):
            template.write({'attachment_ids': [(4, invalid.id)]})

    def test_clear_preserves_uploaded_attachments(self):
        """Generating the constructor book must only delete the previously
        GENERATED documents, never the user uploaded ones."""
        uploaded = self.env['ir.attachment'].create({
            'name': 'poza_santier.jpg',
            'datas': base64.b64encode(b'fake image'),
            'res_model': 'project.task',
            'res_id': self.task.id,
        })
        processed = self.env['ir.attachment'].create({
            'name': 'generat.docx',
            'datas': base64.b64encode(b'fake doc'),
            'res_model': 'project.task',
            'res_id': self.task.id,
            'attachment_source': 'processed',
        })
        wizard = self.env['document.render.wizard'].create({
            'project_id': self.project.id,
        })
        wizard._clear_existing_attachments()
        self.assertTrue(uploaded.exists(), "Uploaded attachment was deleted!")
        self.assertFalse(processed.exists())

    def test_wizard_default_get_from_task(self):
        """Opening the wizard from a task must resolve the task's project
        and list its OPIS files (used to crash / use a wrong project)."""
        attachment = self.create_docx_attachment('sablon.docx')
        template = self.env['document.template'].create({
            'name': 'Template',
            'attachment_ids': [(6, 0, [attachment.id])],
        })
        self.task.write({
            'document_template_ids': [(6, 0, [template.id])],
            'opis_parameter_ids': [(0, 0, {
                'name': 'sablon.docx',
                'document_sablon_id': attachment.id,
            })],
        })
        res = self.env['document.render.wizard'].with_context(
            active_id=self.task.id, active_model='project.task',
        ).default_get(['project_id', 'task_id', 'file_selection_ids'])
        self.assertEqual(res['project_id'], self.project.id)
        self.assertEqual(res['task_id'], self.task.id)
        self.assertEqual(len(res['file_selection_ids']), 1)
        selection_vals = res['file_selection_ids'][0][2]
        self.assertEqual(selection_vals['attachment_id'], attachment.id)
        self.assertEqual(selection_vals['document_template_id'], template.id)

    def test_project_render(self):
        """Rendering the documents of a PROJECT (no OPIS lines) must work
        and produce processed attachments on the project."""
        attachment = self.create_docx_attachment('sablon.docx', variables=['foo'])
        template = self.env['document.template'].create({
            'name': 'Template',
            'attachment_ids': [(6, 0, [attachment.id])],
        })
        self.project.write({
            'document_template_ids': [(6, 0, [template.id])],
            'parameter_ids': [(0, 0, {'key': 'foo', 'value': 'bar'})],
        })
        self.project.render()
        generated = self.env['ir.attachment'].search([
            ('res_model', '=', 'project.project'),
            ('res_id', '=', self.project.id),
            ('attachment_source', '=', 'processed'),
        ])
        self.assertEqual(len(generated), 1)
        self.assertEqual(generated.document_template_id, template)
        document = Document(BytesIO(base64.b64decode(generated.datas)))
        text = "\n".join(p.text for p in document.paragraphs)
        self.assertIn('bar', text)
        self.assertNotIn('{{foo}}', text)

    def test_template_write_replace_command_validated(self):
        """The (6, 0, ids) replace command on write must be validated
        like the other x2many commands."""
        valid = self.create_docx_attachment('valid.docx')
        template = self.env['document.template'].create({
            'name': 'Template',
            'attachment_ids': [(6, 0, [valid.id])],
        })
        invalid = self.env['ir.attachment'].create({
            'name': 'invalid.txt',
            'datas': base64.b64encode(b'hello'),
            'mimetype': 'text/plain',
        })
        with self.assertRaises(ValidationError):
            template.write({'attachment_ids': [(6, 0, [invalid.id])]})

    def test_render_filename_fallback(self):
        """An OPIS line without code/prefix/name must generate a document
        named after the template attachment, not '__.docx'."""
        attachment = self.create_docx_attachment('sablon.docx')
        template = self.env['document.template'].create({
            'name': 'Template',
            'attachment_ids': [(6, 0, [attachment.id])],
        })
        self.task.write({
            'document_template_ids': [(6, 0, [template.id])],
            'opis_parameter_ids': [(0, 0, {
                'name': 'sablon.docx',
                'document_sablon_id': attachment.id,
            })],
        })
        self.task.render()
        generated = self.env['ir.attachment'].search([
            ('res_model', '=', 'project.task'),
            ('res_id', '=', self.task.id),
            ('attachment_source', '=', 'processed'),
        ])
        self.assertEqual(len(generated), 1)
        self.assertEqual(generated.name, 'sablon.docx')
        self.assertEqual(generated.document_template_id, template)

    def test_update_opis_parameters(self):
        """The OPIS metadata edited in the wizard is written back on the
        task OPIS lines before rendering."""
        from datetime import date

        attachment = self.create_docx_attachment('sablon.docx')
        template = self.env['document.template'].create({
            'name': 'Template',
            'attachment_ids': [(6, 0, [attachment.id])],
        })
        self.task.write({
            'document_template_ids': [(6, 0, [template.id])],
            'opis_parameter_ids': [(0, 0, {
                'name': 'sablon.docx',
                'document_sablon_id': attachment.id,
            })],
        })
        wizard = self.env['document.render.wizard'].create({
            'project_id': self.project.id,
        })
        selection = self.env['document.render.wizard.file.selection'].create({
            'wizard_id': wizard.id,
            'name': 'sablon.docx',
            'attachment_id': attachment.id,
            'task_id': self.task.id,
            'denumire_document_opis': 'Proces verbal',
            'prefix_document': 'PV',
            'cod_document': 'PV-01',
            'data_document': date(2026, 7, 6),
            'selected': True,
        })
        wizard._update_opis_parameters(selection)
        opis_param = self.task.opis_parameter_ids
        self.assertEqual(opis_param.denumire_document_opis, 'Proces verbal')
        self.assertEqual(opis_param.prefix_document, 'PV')
        self.assertEqual(opis_param.cod_document, 'PV-01')
        self.assertEqual(opis_param.data_document, date(2026, 7, 6))
