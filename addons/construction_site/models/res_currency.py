# License OPL-1.0 or later
# (https://www.odoo.com/documentation/user/14.0/legal/licenses/licenses.html#).

from odoo import models


class ResCurrency(models.Model):
    _inherit = "res.currency"

    def _resolve_rate_date(self, currency, company, date):
        """res.currency._get_rates picks the latest res.currency.rate on or
        before `date` for `currency` (falling back to the earliest one at
        all if none precede it) -- never requiring an exact match. This
        mirrors that lookup to report which date's rate is actually used,
        since it can differ from the date requested (e.g. a sale order's
        date_order). The company's own currency needs no rate (always 1.0),
        so it trivially matches whatever date was requested.
        """
        company = company.root_id
        if currency == company.currency_id:
            return date
        Rate = self.env['res.currency.rate']
        domain = [
            ('currency_id', '=', currency.id),
            ('company_id', 'in', (False, company.id)),
        ]
        rate = Rate.search(domain + [('name', '<=', date)], order='company_id, name desc', limit=1)
        if not rate:
            rate = Rate.search(domain, order='company_id, name asc', limit=1)
        return rate.name if rate else date

    def _resolve_conversion_rate_date(self, from_currency, to_currency, company, date):
        """The real date behind a from_currency -> to_currency conversion at
        `date`: the later of whichever currencies actually needed a rate
        lookup. The company's own currency trivially "resolves" to `date`
        itself (see _resolve_rate_date) without ever looking anything up,
        so it must be excluded here -- including it in the max() would
        mask a real divergence on the other side (max(date, earlier_date)
        is always just date again)."""
        company = company.root_id
        resolved_dates = [
            self._resolve_rate_date(currency, company, date)
            for currency in (from_currency, to_currency)
            if currency != company.currency_id
        ]
        return max(resolved_dates) if resolved_dates else date

    @staticmethod
    def _rounding_diff(converted_parts, direct_total):
        """The gap between summing independently-converted parts and
        converting their already-summed total directly -- by construction,
        this can only ever be rounding, never a data mismatch. Shared by
        the change-currency wizard (per-task Planned Profit, project
        Revenue/Expense) and the currency-change log on project.project."""
        return sum(converted_parts) - direct_total
