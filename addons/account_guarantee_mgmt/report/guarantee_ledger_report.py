from odoo import models, api, _


class GuaranteeLedgerReport(models.AbstractModel):
    _name = 'report.account_guarantee_mgmt.report_guarantee_ledger_template'
    _description = 'Logica Raport Fisa Garantie'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        Această metodă pregătește datele pentru template-ul QWeb.
        docids: ID-urile înregistrărilor account.guarantee selectate pentru printare.
        """
        docs = self.env['account.guarantee'].browse(docids)

        # Putem injecta calcule suplimentare sau grupări aici
        # De exemplu, pre-calculăm liniile de jurnal pentru a nu supraîncărca template-ul XML

        report_data = []
        for doc in docs:
            # Căutăm toate liniile contabile postate legate de această garanție
            move_lines = self.env['account.move.line'].search([
                ('guarantee_id', '=', doc.id),
                ('parent_state', '=', 'posted')
            ], order='date asc, id asc')

            report_data.append({
                'guarantee': doc,
                'lines': move_lines,
            })

        return {
            'doc_ids': docids,
            'doc_model': 'account.guarantee',
            'docs': docs,
            'report_data': report_data,
            'company': self.env.company,
        }