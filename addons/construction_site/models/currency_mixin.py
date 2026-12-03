from odoo import api, fields, models
import logging

_logger = logging.getLogger(__name__)

class CurrencyMixin(models.AbstractModel):
    _name = 'currency.mixin'
    _description = 'Currency Mixin'

    # Fields converted on a currency switch. Listed in _price_fields, a
    # field also listed in _effective_price_fields is a *realized* amount
    # (actually purchased, actually worked) and is rated at
    # _effective_conversion_date instead of _conversion_date -- everything
    # else is a planned/quoted estimate and keeps the latter.
    _price_fields = []
    _effective_price_fields = []

    # Metadata for the currency-change preview (see project.task._get_currency_preview_categories)
    _preview_qty_field = None
    _preview_unit_cost_field = None
    _preview_total_cost_field = None

    def _preview_item_name(self):
        """Display label for one line in the currency-change preview.
        Defaults to display_name; override where that isn't meaningful
        (e.g. a line model with no _rec_name of its own)."""
        self.ensure_one()
        return self.display_name

    def _get_price_fields(self):
        """
        Recalculated fields on currency conversion
        Usage:
        ``super()._get_price_fields() + [...]``.
        """
        return self._price_fields

    def _get_effective_price_fields(self):
        """Same composability note as _get_price_fields, for the subset of
        price fields rated at _effective_conversion_date."""
        return self._effective_price_fields

    conversion_history = fields.Json(string="Conversion History", default=list)

    @property
    def _from_currency(self):
        project = getattr(self,'project_id',self) # fallback to self for project_project
        history = project.currency_history

        if history and len(history) > 1:
            return self.env['res.currency'].browse(history[1]['currency_id'])
        return self.env['res.currency']

    @property
    def _conversion_date(self):
        """Rate date for a *planned* field: this record's own sale order
        (directly, or through ``task_id`` for every line model), else the
        project's sale order, else today -- which is also the date the
        currency actually changed, since conversion always runs
        synchronously with the switch."""
        sale_order = self.env['sale.order']
        if 'sale_order_id' in self._fields:
            sale_order = self.sale_order_id
        elif 'task_id' in self._fields:
            sale_order = self.task_id.sale_order_id
        if not sale_order:
            project = getattr(self, 'project_id', self)
            sale_order = project.sale_order_id
        date = sale_order.date_order
        return fields.Date.to_date(date) if date else fields.Date.context_today(self)

    @property
    def _effective_conversion_date(self):
        """Rate date for an *effective* (realized) field: the date of
        whatever actually happened -- a purchase, a timesheet -- not the
        date the currency was switched. No generic acquisition document
        exists at this level, so the base implementation falls back to
        ``_conversion_date``; models with one (a purchase order, a
        timesheet...) override this."""
        return self._conversion_date

    def convert_price(self, price, from_currency, date=None):
        date = date or fields.Date.today()
        if self.currency_id != from_currency:
            return from_currency._convert(price,self.currency_id,self.company_id or self.env.company,date)
        return price

    def convert_all_prices(self, date=None):
        from_currency = self._from_currency

        planned_date = date or self._conversion_date
        effective_date = date or self._effective_conversion_date
        
        vals = {}
        changes = {}

        effective_price_fields = self._get_effective_price_fields()
        for field in self._get_price_fields():
            val = self[field]
            if val:
                field_date = effective_date if field in effective_price_fields else planned_date
                converted = self.convert_price(val, from_currency, field_date)
                vals[field] = converted
                changes[field] = {'from': val, 'to': converted, 'date': str(field_date)}

        if vals:
            history = self.conversion_history or []
            history.insert(0, {
                'date': str(planned_date),
                'from_currency': from_currency.name if from_currency else None,
                'to_currency': self.currency_id.name if self.currency_id else None,
                'changes': changes,
            })
            vals['conversion_history'] = history
            self.write(vals)
