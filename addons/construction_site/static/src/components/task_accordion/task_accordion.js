import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { formatMonetary } from "@web/views/fields/formatters";
import { formatDate } from "@web/core/l10n/dates";

class TaskAccordion extends Component {
    static template = 'construction_site.TaskAccordion';
    static props = { ...standardFieldProps };

    setup() {
        this.state = useState({ open: {} });
    }

    get records(){
        const list = this.props.record.data[this.props.name];
        if (!list) return [];
        return list.records;
    }

    get groups(){
        const groups = [];
        const byTaskId = new Map();
        for (const rec of this.records) {
            const taskId = rec.data.task_id.id;
            let group = byTaskId.get(taskId);
            if (!group) {
                group = {
                    id: taskId,
                    name: rec.data.task_name,
                    // Same rate/date/currencies for every row under this
                    // task (see action_preview), so one read from the
                    // first row encountered is enough.
                    exchangeRate: rec.data.exchange_rate,
                    rateDate: rec.data.rate_date,
                    actualRateDate: rec.data.actual_rate_date,
                    beforeCurrency: rec.data.before_currency_id,
                    afterCurrency: rec.data.after_currency_id,
                    lines: [],
                    categories: [],
                };
                byTaskId.set(taskId, group);
                groups.push(group);
            }
            if (rec.data.category) {
                let category = group.categories.find((c) => c.category === rec.data.category);
                if (!category) {
                    category = { category: rec.data.category, label: rec.data.category_label, lines: [] };
                    group.categories.push(category);
                }
                category.lines.push(rec);
            } else {
                group.lines.push(rec);
            }
        }
        return groups;
    }

    isOpen(key, defaultOpen = true){
        return this.state.open[key] ?? defaultOpen;
    }

    toggle(key, defaultOpen = true){
        this.state.open[key] = !this.isOpen(key, defaultOpen);
    }

    formatMoney(amount, currency){
        return formatMonetary(amount, { currencyId: currency?.id });
    }

    formatRateDate(date){
        return formatDate(date);
    }

    formatRate(rate){
        return rate?.toFixed(4);
    }

    // Prefix a + sign on a gain -- formatMonetary already shows "-" for a loss.
    formatRoundingDiff(diff, currency){
        return (diff > 0 ? "+" : "") + this.formatMoney(diff, currency);
    }

    // rate_date/actual_rate_date are distinct Luxon DateTime instances, so
    // `!==` would always be true between them even on the same calendar
    // day -- compare their ISO dates instead.
    datesDiffer(a, b){
        if (!a || !b) return a !== b;
        return a.toISODate() !== b.toISODate();
    }
}

registry.category("fields").add("task_accordion",{
    component: TaskAccordion,
    supportedTypes: ["one2many"],
    relatedFields: [
        { name: "task_id", type: "many2one" },
        { name: "exchange_rate", type: "float" },
        { name: "rate_date", type: "date" },
        { name: "actual_rate_date", type: "date" },
        { name: "category", type: "char" },
        { name: "category_label", type: "char" },
        { name: "item_name", type: "char" },
        { name: "item_qty", type: "float" },
        { name: "before_unit_cost", type: "monetary" },
        { name: "after_unit_cost", type: "monetary" },
        { name: "before_total_cost", type: "monetary" },
        { name: "after_total_cost", type: "monetary" },
        { name: "rounding_diff", type: "monetary" },
    ],
})
