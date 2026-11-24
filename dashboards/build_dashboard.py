"""Builds frank-energie.json (the Lovelace dashboard). Layout follows the Frank app:
Vandaag (market price chart + amount cards), Prijzen, Inzichten (usage and costs), Facturen, Zon en slim."""
import json, pathlib
P = "sensor.frank_insights_"
FULL = {"columns": "full"}
LOW, MID, HIGH = "#2e9d57", "#f5a524", "#e5484d"

def tile(e, name=None, icon=None, **kw):
    d = {"type": "tile", "entity": e if "." in e else P + e, "vertical": False}
    if name: d["name"] = name
    if icon: d["icon"] = icon
    d.update(kw); return d
def head(t, icon): return {"type": "heading", "heading": t, "heading_style": "title", "icon": icon}
def sec(*cards, **kw): return {"type": "grid", "cards": list(cards), **kw}
def md(content): return {"type": "markdown", "content": content, "grid_options": FULL}

def lvl_series(entity, level, name, color, attr="prices", key="all_in"):
    return {"entity": P + entity, "name": name, "type": "column", "color": color, "show": {"legend_value": False},
            "data_generator": f"return (entity.attributes.{attr}||[]).map(d=>[new Date(d.start).getTime(), d.level==='{level}' ? d.{key} : 0]);"}
def price_chart(title, entity, span="2d", height=280, stacked=True):
    return {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": span, "span": {"start": "day"},
            "header": {"show": True, "title": title, "show_states": False},
            "now": {"show": True, "label": "Nu", "color": "#4f8cff"},
            "apex_config": {"chart": {"height": height, "width": "100%", "stacked": True}, "plotOptions": {"bar": {"columnWidth": "92%", "borderRadius": 3}},
                            "legend": {"show": True, "position": "bottom"}, "dataLabels": {"enabled": False},
                            "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "HH:mm"}},
                            "yaxis": {"decimalsInFloat": 2, "min": 0}, "tooltip": {"shared": False}},
            "series": [lvl_series(entity, "low", "Laag", LOW), lvl_series(entity, "normal", "Normaal", MID), lvl_series(entity, "high", "Hoog", HIGH)]}
def hours_chart(title, entity, key, name, color, ctype="column", height=230, unit_fix=None, extra=None):
    d = {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": "24h", "span": {"start": "day", "offset": "-1d"},
         "header": {"show": True, "title": title, "show_states": False},
         "apex_config": {"chart": {"height": height, "width": "100%"}, "plotOptions": {"bar": {"columnWidth": "85%", "borderRadius": 3}},
                         "legend": {"show": bool(extra)}, "dataLabels": {"enabled": False},
                         "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "HH:mm"}}, "yaxis": {"decimalsInFloat": 2}},
         "series": [{"entity": P + entity, "name": name, "type": ctype, "color": color,
                     "data_generator": f"return (entity.attributes.hours||[]).filter(d=>d.{key}!==null&&d.{key}!==undefined).map(d=>[new Date(d.start).getTime(), d.{key}]);"}]}
    if extra: d["series"].append(extra)
    return d
def days_chart(title, series, height=230):
    return {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": "31d", "header": {"show": True, "title": title, "show_states": False},
            "apex_config": {"chart": {"height": height, "width": "100%"}, "plotOptions": {"bar": {"columnWidth": "70%", "borderRadius": 3}},
                            "legend": {"show": True}, "dataLabels": {"enabled": False}, "stroke": {"width": [0, 3], "curve": "straight"},
                            "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "d MMM"}}, "yaxis": {"decimalsInFloat": 0}},
            "series": series}
def dgen(e, name, key, typ, color):
    return {"entity": P + e, "name": name, "type": typ, "color": color,
            "data_generator": f"return (entity.attributes.days||[]).filter(d=>d.{key}!==null).map(d=>[new Date(d.date).getTime(), d.{key}]);"}

LEVEL_NL = "{{ {'low':'Laag','normal':'Normaal','high':'Hoog'}.get(states('" + P + "electricity_price_level'),'-') }}"
LEVEL_COLOR = "{{ {'low':'green','normal':'orange','high':'red'}.get(states('" + P + "electricity_price_level'),'grey') }}"
DOT = "{{ {'low':'🟢','normal':'🟠','high':'🔴'}.get(states('" + P + "electricity_price_level'),'⚪') }}"
hero = {"type": "markdown", "grid_options": FULL, "content":
        "Stroomprijs nu (all-in)\n# " + DOT + " € {{ '%.3f'|format(states('" + P + "electricity_price_now_all_in') | float(0)) }} /kWh\n"
        "Prijsniveau **" + LEVEL_NL + "** · straks € {{ '%.3f'|format(states('" + P + "electricity_price_next_slot') | float(0)) }}"}
month = {"type": "custom:mushroom-template-card", "grid_options": FULL, "icon": "mdi:cash-multiple",
         "icon_color": "{{ 'red' if states('" + P + "cost_difference_this_month_actual_expected') | float(0) > 0 else 'green' }}",
         "primary": "€ {{ '%.2f'|format(states('" + P + "actual_cost_this_month_so_far') | float(0)) }} deze maand",
         "secondary": "{% set d = states('" + P + "cost_difference_this_month_actual_expected') | float(0) %}€ {{ '%.2f'|format(d|abs) }} {{ 'boven' if d > 0 else 'onder' }} verwachting (€ {{ '%.2f'|format(states('" + P + "expected_cost_this_month_so_far') | float(0)) }})",
         "layout": "horizontal"}
invoice_card = {"type": "custom:mushroom-template-card", "grid_options": FULL, "icon": "mdi:receipt-text",
                "primary": "Factuur € {{ '%.2f'|format(states('" + P + "invoice_current_period') | float(0)) }}",
                "secondary": "Komende € {{ '%.2f'|format(states('" + P + "invoice_upcoming_period') | float(0)) }} · termijn € {{ '%.2f'|format(states('" + P + "monthly_advance_payment') | float(0)) }}",
                "tap_action": {"action": "navigate", "navigation_path": "/frank-energie/facturen"}}

today = [
    sec(head("Stroomprijs nu", "mdi:flash"), hero,
        tile("electricity_cheapest_moment_today", "Goedkoopst vandaag", "mdi:arrow-down-bold", state_content=["local_time"]),
        tile("electricity_most_expensive_moment_today", "Duurst vandaag", "mdi:arrow-up-bold", state_content=["local_time"]),
        tile("electricity_price_average_today", "Gemiddeld vandaag", "mdi:chart-line-variant"),
        tile("electricity_price_average_tomorrow", "Gemiddeld morgen", "mdi:calendar-arrow-right"),
        price_chart("Stroomprijs per uur (all-in, vandaag en morgen)", "electricity_price_now_all_in")),
    sec(head("Jouw energie", "mdi:home-lightning-bolt-outline"), month, invoice_card,
        tile("gas_price_now_all_in", "Gasprijs nu", "mdi:fire"),
        tile("smart_feed_in_result_this_month", "Slim terugleveren (maand)", "mdi:solar-power"),
        tile("unread_messages", "Berichten", "mdi:email-outline")),
]
prices = [
    sec(head("Stroom", "mdi:flash"),
        tile("electricity_price_now_all_in", "All-in nu", "mdi:flash"), tile("electricity_market_price_now", "Marktprijs+ nu", "mdi:cash"),
        tile("electricity_price_lowest_today", "Laagste", "mdi:arrow-down"), tile("electricity_price_highest_today", "Hoogste", "mdi:arrow-up"),
        price_chart("All-in prijs per uur", "electricity_price_now_all_in"),
        {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": "2d", "span": {"start": "day"},
         "header": {"show": True, "title": "Marktprijs+ en all-in", "show_states": False}, "now": {"show": True, "label": "Nu", "color": "#4f8cff"},
         "apex_config": {"chart": {"height": 220, "width": "100%"}, "stroke": {"curve": "stepline", "width": 3}, "legend": {"show": True},
                         "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "HH:mm"}}, "yaxis": {"decimalsInFloat": 2}},
         "series": [{"entity": P + "electricity_price_now_all_in", "name": "All-in", "type": "line", "color": "#4f8cff",
                     "data_generator": "return (entity.attributes.prices||[]).map(d=>[new Date(d.start).getTime(), d.all_in]);"},
                    {"entity": P + "electricity_price_now_all_in", "name": "Marktprijs+", "type": "line", "color": "#9aa4b2",
                     "data_generator": "return (entity.attributes.prices||[]).map(d=>[new Date(d.start).getTime(), d.market_plus]);"}]}),
    sec(head("Gas", "mdi:fire"),
        tile("gas_price_now_all_in", "All-in nu", "mdi:fire"), tile("gas_price_next_slot", "Straks", "mdi:fire-circle"),
        tile("gas_price_lowest_today", "Laagste", "mdi:arrow-down"), tile("gas_price_highest_today", "Hoogste", "mdi:arrow-up"),
        {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": "2d", "span": {"start": "day"},
         "header": {"show": True, "title": "Gasprijs per uur", "show_states": False}, "now": {"show": True, "label": "Nu", "color": "#4f8cff"},
         "apex_config": {"chart": {"height": 200, "width": "100%"}, "plotOptions": {"bar": {"columnWidth": "92%", "borderRadius": 3}}, "legend": {"show": False}, "dataLabels": {"enabled": False},
                         "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "HH:mm"}}, "yaxis": {"decimalsInFloat": 2, "min": 0}},
         "series": [{"entity": P + "gas_price_now_all_in", "name": "Gas all-in", "type": "column", "color": "#f5a524",
                     "data_generator": "return (entity.attributes.prices||[]).map(d=>[new Date(d.start).getTime(), d.all_in]);"}]},
        head("Opbouw stroomprijs nu", "mdi:calculator"),
        {"type": "custom:apexcharts-card", "grid_options": FULL, "chart_type": "donut", "header": {"show": True, "title": "Waar betaal je voor?", "show_states": False},
         "apex_config": {"chart": {"height": 260}, "legend": {"position": "bottom"}, "dataLabels": {"enabled": False}, "plotOptions": {"pie": {"donut": {"size": "62%"}}}},
         "series": [{"entity": P + "tariff_market_price", "name": "Marktprijs", "float_precision": 4, "color": "#4f8cff"}, {"entity": P + "tariff_vat_on_market_price", "name": "Btw", "float_precision": 4, "color": "#9aa4b2"},
                    {"entity": P + "tariff_sourcing_markup", "name": "Inkoopopslag", "float_precision": 4, "color": "#f5a524"}, {"entity": P + "tariff_energy_tax", "name": "Energiebelasting", "float_precision": 4, "color": "#2e9d57"}]}),
]
insights = [
    sec(head("Gisteren", "mdi:calendar-today"),
        tile("electricity_usage_last_full_day", "Stroom", "mdi:flash"), tile("electricity_cost_last_full_day", "Stroom €", "mdi:currency-eur"),
        tile("gas_usage_last_full_day", "Gas", "mdi:fire"), tile("gas_cost_last_full_day", "Gas €", "mdi:currency-eur"),
        tile("feed_in_last_full_day", "Teruglevering", "mdi:solar-power"), tile("net_cost_last_full_day", "Netto kosten", "mdi:calculator-variant"),
        hours_chart("Werkelijke kosten gisteren per uur (€)", "electricity_cost_last_full_day", "cost", "Stroomkosten", "#4f8cff"),
        hours_chart("Verbruik gisteren per uur (kWh)", "electricity_cost_last_full_day", "usage", "Stroomverbruik", "#7c5cff"),
        hours_chart("Gaskosten gisteren per uur (€)", "gas_cost_last_full_day", "cost", "Gaskosten", "#f5a524", height=200)),
    sec(head("Deze maand", "mdi:calendar-month"),
        tile("actual_cost_this_month_so_far", "Werkelijk", "mdi:cash-check"), tile("expected_cost_this_month_so_far", "Verwacht", "mdi:cash-clock"),
        tile("cost_difference_this_month_actual_expected", "Verschil", "mdi:scale-unbalanced"), tile("data_completeness", "Data compleet", "mdi:database-check-outline"),
        days_chart("Kosten per dag: verwacht en werkelijk",
                   [dgen("expected_cost_this_month_so_far", "Verwacht", "expected", "line", "#9aa4b2"), dgen("actual_cost_this_month_so_far", "Werkelijk", "actual", "column", "#ff7043")]),
        head("Gewogen gemiddelde prijs", "mdi:scale-balance"),
        md("Het moment waarop je energie verbruikt bepaalt je gemiddelde prijs. Gemiddelde Marktprijs+ gisteren, gewogen naar jouw verbruik."),
        tile("electricity_average_price_yesterday", "Stroom (all-in)", "mdi:flash"), tile("gas_average_price_yesterday", "Gas (all-in)", "mdi:fire"),
        hours_chart("Gemiddelde Marktprijs+ per uur gisteren", "electricity_average_price_yesterday", "market_plus", "Marktprijs+", "#7c5cff", ctype="line", height=200),
        tile("electricity_data_arrived_at", "Stroomdata binnen", "mdi:clock-check-outline"), tile("gas_data_arrived_at", "Gasdata binnen", "mdi:clock-check-outline")),
]
invoices = [
    sec(head("Facturen", "mdi:file-document-outline"),
        tile("invoice_previous_period", "Vorige", "mdi:receipt-text-check"), tile("invoice_current_period", "Huidige", "mdi:receipt-text"),
        tile("invoice_upcoming_period", "Komende", "mdi:receipt-text-clock"), tile("monthly_advance_payment", "Termijnbedrag", "mdi:bank"),
        {"type": "custom:frank-invoices-card", "entity": P + "number_of_invoices", "title": "Alle facturen", "grid_options": FULL}),
    sec(head("Contract", "mdi:file-sign"),
        tile("contract", "Product", "mdi:file-sign"), tile("contract_started", "Ingegaan", "mdi:calendar-start"),
        tile("grid_operator", "Netbeheerder", "mdi:transmission-tower"), tile("meter_type", "Meter", "mdi:meter-electric-outline"),
        tile("price_interval", "Prijsinterval", "mdi:timer-outline"), tile("estimated_feed_in_per_year", "Geschat terug/jaar", "mdi:solar-power"),
        head("Facturatievolumes", "mdi:counter"),
        tile("electricity_volume_for_invoicing", "Stroom", "mdi:flash"), tile("gas_volume_for_invoicing", "Gas", "mdi:fire"), tile("feed_in_volume_for_invoicing", "Terug", "mdi:solar-power"),
        head("Account", "mdi:account-outline"),
        tile("ere_certificate_status", "ERE-certificaten", "mdi:certificate-outline"), tile("trees", "Bomen", "mdi:tree"),
        tile("meter_reading_exports", "Exports", "mdi:file-export-outline"), tile("logged_in_devices", "Ingelogde apparaten", "mdi:cellphone-lock"),
        tile("service_notice", "Servicemelding", "mdi:bell-alert-outline"),
        head("Instellingen", "mdi:cog-outline"),
        tile("write_access", "Schrijftoegang", "mdi:pencil-lock-outline", tap_action={"action": "navigate", "navigation_path": "/config/integrations/integration/frank_energie_insights"}),
        tile("button.frank_insights_mark_messages_as_read", "Berichten gelezen", "mdi:email-check-outline", tap_action={"action": "toggle"})),
]
smart = [
    sec(head("Slim terugleveren (zon)", "mdi:solar-panel-large"),
        tile("smart_feed_in_result_this_month", "Resultaat maand", "mdi:trophy-outline"), tile("smart_feed_in_savings_this_month", "Besparing", "mdi:piggy-bank-outline"),
        tile("smart_feed_in_bonus_this_month", "Bonus", "mdi:gift-outline"), tile("fed_back_this_month", "Teruggeleverd", "mdi:transmission-tower-import"),
        tile("smart_feed_in_result_total", "Totaal", "mdi:chart-line"), tile("solar_system_status", "Omvormer", "mdi:solar-power-variant"),
        {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": "31d", "header": {"show": True, "title": "Resultaat per dag (€)", "show_states": False},
         "apex_config": {"chart": {"height": 220, "width": "100%"}, "plotOptions": {"bar": {"columnWidth": "70%", "borderRadius": 3}}, "legend": {"show": False}, "dataLabels": {"enabled": False},
                         "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "d MMM"}}},
         "series": [dgen("fed_back_this_month", "Resultaat", "result", "column", "#f5c518")]}),
    sec(head("Slimme functies van je account", "mdi:lightning-bolt-circle"),
        tile("smart_feed_in", "Slim terugleveren", "mdi:solar-power"), tile("smart_battery_trading", "Slim handelen (accu)", "mdi:home-battery"),
        tile("smart_charging", "Slim laden", "mdi:ev-station"), tile("smart_heating_cooling", "Slim verwarmen", "mdi:heat-pump"), tile("smart_pool", "Slim zwembad", "mdi:pool"),
        md("Apparaten (accu, laadpaal, auto, warmtepomp, zwembad) verschijnen vanzelf als eigen apparaat zodra Frank ze voor je account activeert.")),
]
mk = lambda t, p, i, s: {"title": t, "path": p, "icon": i, "type": "sections", "max_columns": 2, "sections": s}
cfg = {"title": "Frank Energie", "views": [mk("Vandaag", "overzicht", "mdi:home-lightning-bolt", today), mk("Prijzen", "prijzen", "mdi:chart-bar", prices),
       mk("Inzichten", "inzichten", "mdi:chart-areaspline", insights), mk("Facturen", "facturen", "mdi:file-document-outline", invoices), mk("Zon en slim", "slim", "mdi:solar-power", smart)]}
out = pathlib.Path(__file__).with_name("frank-energie.json")
out.write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
print("views:", [v["path"] for v in cfg["views"]], len(out.read_text()), "bytes")
