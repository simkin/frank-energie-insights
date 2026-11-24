"""Builds frank-energie.json (Dutch) or frank-energie.en.json (English): `python build_dashboard.py [nl|en]`.
Builds the Lovelace dashboard. Layout follows the Frank app:
Vandaag (market price chart + amount cards), Prijzen, Inzichten (usage and costs), Facturen, Zon en slim."""
import json, pathlib, sys
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
LANG = ARGS[0] if ARGS else "nl"  # nl (default) or en
STATS = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--stats=")), "")  # e.g. --stats=71620f (the suffix of the statistic ids)
assert LANG in ("nl", "en")
P = "sensor.frank_insights_"
FULL = {"columns": "full"}
LOW, MID, HIGH = "#2e9d57", "#f5a524", "#e5484d"

NL_STATE = {"smart_feed_in", "smart_battery_trading", "smart_charging", "smart_heating_cooling", "smart_pool",
            "meter_type", "ere_certificate_status", "service_notice", "write_access", "grid_congestion_consent"}

def tile(e, name=None, icon=None, **kw):
    d = {"type": "tile", "entity": e if "." in e else P + e, "vertical": False}
    if LANG == "nl" and e in NL_STATE:
        d["state_content"] = ["label_nl"]  # Dutch label attribute of the sensor (the state itself follows the HA language)
    if name: d["name"] = name
    if icon: d["icon"] = icon
    d.update(kw); return d
def vis(e):
    """Show a card only while its entity has a value."""
    return [{"condition": "state", "entity": e if "." in e else P + e, "state_not": "unavailable"}]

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

TX = {"nl": {"brands": "Merken die je kunt koppelen", "battery": "Accu", "hvac": "Warmtepomp en airco", "pv": "Zonnestroom", "stats_hint": "Deze reeksen worden elke dag bijgewerkt en zijn te kiezen in het [Energie-dashboard](/config/energy): *Frank Electricity consumption* met *Frank Electricity cost*.", "stat_el": "Stroomverbruik per dag (kWh)", "stat_elc": "Stroomkosten per dag (€)", "stat_gas": "Gasverbruik per dag (m³)", "stat_fi": "Teruglevering per dag (kWh)", "hours": "uur", "now": "nu actief", "windows": "**Goedkoopste vensters** (aaneengesloten, vanaf nu)", "price_now": "Stroomprijs nu (all-in)", "level": "Prijsniveau", "next": "straks", "this_month": "deze maand", "above": "boven", "below": "onder",
             "expectation": "verwachting", "invoice": "Factuur", "upcoming": "Komende", "term": "termijn"},
      "en": {"brands": "Brands you can connect", "battery": "Battery", "hvac": "Heat pump and A/C", "pv": "Solar", "stats_hint": "These series are updated daily and can be picked in the [Energy dashboard](/config/energy): *Frank Electricity consumption* with *Frank Electricity cost*.", "stat_el": "Electricity usage per day (kWh)", "stat_elc": "Electricity cost per day (EUR)", "stat_gas": "Gas usage per day (m3)", "stat_fi": "Feed-in per day (kWh)", "hours": "hours", "now": "active now", "windows": "**Cheapest windows** (consecutive, from now)", "price_now": "Electricity price now (all-in)", "level": "Price level", "next": "next", "this_month": "this month", "above": "above", "below": "below",
             "expectation": "expectation", "invoice": "Invoice", "upcoming": "Upcoming", "term": "advance"}}[LANG]
LVL = {"nl": ("Laag", "Normaal", "Hoog"), "en": ("Low", "Normal", "High")}[LANG]
LEVEL_NL = "{{ {'low':'" + LVL[0] + "','normal':'" + LVL[1] + "','high':'" + LVL[2] + "'}.get(states('" + P + "electricity_price_level'),'-') }}"
LEVEL_COLOR = "{{ {'low':'green','normal':'orange','high':'red'}.get(states('" + P + "electricity_price_level'),'grey') }}"
DOT = "{{ {'low':'🟢','normal':'🟠','high':'🔴'}.get(states('" + P + "electricity_price_level'),'⚪') }}"
hero = {"type": "markdown", "grid_options": FULL, "content":
        TX["price_now"] + "\n# " + DOT + " € {{ '%.3f'|format(states('" + P + "electricity_price_now_all_in') | float(0)) }} /kWh\n" +
        TX["level"] + " **" + LEVEL_NL + "** · " + TX["next"] + " € {{ '%.3f'|format(states('" + P + "electricity_price_next_slot') | float(0)) }}"}
month = {"type": "custom:mushroom-template-card", "grid_options": FULL, "icon": "mdi:cash-multiple",
         "icon_color": "{{ 'red' if states('" + P + "cost_difference_this_month_actual_expected') | float(0) > 0 else 'green' }}",
         "primary": "€ {{ '%.2f'|format(states('" + P + "actual_cost_this_month_so_far') | float(0)) }} " + TX["this_month"],
         "secondary": "{% set d = states('" + P + "cost_difference_this_month_actual_expected') | float(0) %}€ {{ '%.2f'|format(d|abs) }} {{ '" + TX["above"] + "' if d > 0 else '" + TX["below"] + "' }} " + TX["expectation"] + " (€ {{ '%.2f'|format(states('" + P + "expected_cost_this_month_so_far') | float(0)) }})",
         "layout": "horizontal"}
invoice_card = {"type": "custom:mushroom-template-card", "grid_options": FULL, "icon": "mdi:receipt-text",
                "primary": TX["invoice"] + " € {{ '%.2f'|format(states('" + P + "invoice_current_period') | float(0)) }}",
                "secondary": TX["upcoming"] + " € {{ '%.2f'|format(states('" + P + "invoice_upcoming_period') | float(0)) }} · " + TX["term"] + " € {{ '%.2f'|format(states('" + P + "monthly_advance_payment') | float(0)) }}",
                "tap_action": {"action": "navigate", "navigation_path": "/frank-energie/facturen"}}


def window_md():
    rows = []
    for h in (2, 3, 4):
        e = P + f"cheapest_{h}_hour_window_start"
        rows.append(f"**{h} " + TX["hours"] + f"**  {{{{ state_attr('{e}','local_start') }}}}–{{{{ state_attr('{e}','local_end') }}}} · € {{{{ '%.3f'|format(state_attr('{e}','average_price') | float(0)) }}}}"
                    f"{{{{ ' · ' ~ '{TX['now']}' if state_attr('{e}','active') else '' }}}}")
    return {"type": "markdown", "grid_options": FULL, "content": TX["windows"] + "\n\n" + "\n\n".join(rows)}

today = [
    sec(head("Vandaag", "mdi:flash"), hero,
        tile("electricity_cheapest_moment_today", "Goedkoopst", "mdi:arrow-down-bold", state_content=["local_time"]),
        tile("electricity_most_expensive_moment_today", "Duurst", "mdi:arrow-up-bold", state_content=["local_time"]),
        tile("electricity_price_average_today", "Gem. vandaag", "mdi:chart-line-variant"),
        tile("electricity_price_average_tomorrow", "Gem. morgen", "mdi:calendar-arrow-right"),
        window_md(),
        price_chart("Stroomprijs per uur (all-in)", "electricity_price_now_all_in")),
    sec(head("Jouw energie", "mdi:home-lightning-bolt-outline"), month, invoice_card,
        tile("gas_price_now_all_in", "Gasprijs nu", "mdi:fire"),
        tile("smart_feed_in_result_this_month", "Zon deze maand", "mdi:solar-power"),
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
         "series": [{"entity": P + "electricity_price_now_all_in", "name": "All-in", "type": "line", "color": "#4f8cff", "float_precision": 4,
                     "data_generator": "return (entity.attributes.prices||[]).map(d=>[new Date(d.start).getTime(), d.all_in]);"},
                    {"entity": P + "electricity_price_now_all_in", "name": "Marktprijs+", "type": "line", "color": "#9aa4b2", "float_precision": 4,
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

def stats_cards():
    if not STATS:
        return []
    ids = lambda k: f"frank_energie_insights:{k}_{STATS}"
    def graph(title, key, unit_note=""):
        return {"type": "statistics-graph", "grid_options": FULL, "title": title, "entities": [ids(key)], "period": "day", "days_to_show": 30,
                "stat_types": ["change"], "chart_type": "bar", "hide_legend": True}
    return [head("Geschiedenis (statistieken)", "mdi:chart-timeline-variant"),
            md(TX["stats_hint"]),
            graph(TX["stat_el"], "electricity_consumption"), graph(TX["stat_elc"], "electricity_cost"),
            graph(TX["stat_gas"], "gas_consumption"), graph(TX["stat_fi"], "feed_in_return")]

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
        tile("electricity_data_arrived_at", "Stroomdata", "mdi:clock-check-outline", state_content=["local_time"]), tile("gas_data_arrived_at", "Gasdata", "mdi:clock-check-outline", state_content=["local_time"])),
] + ([sec(*stats_cards())] if STATS else [])
invoices = [
    sec(head("Facturen", "mdi:file-document-outline"),
        tile("invoice_previous_period", "Vorige", "mdi:receipt-text-check"), tile("invoice_current_period", "Huidige", "mdi:receipt-text"),
        tile("invoice_upcoming_period", "Komende", "mdi:receipt-text-clock"), tile("monthly_advance_payment", "Termijnbedrag", "mdi:bank"),
        {"type": "custom:frank-invoices-card", "entity": P + "number_of_invoices", "title": "Alle facturen", "language": LANG, "grid_options": FULL}),
    sec(head("Contract", "mdi:file-sign"),
        tile("contract", "Product", "mdi:file-sign", grid_options=FULL), tile("contract_started", "Ingegaan", "mdi:calendar-start"),
        tile("grid_operator", "Netbeheerder", "mdi:transmission-tower"), tile("meter_type", "Meter", "mdi:meter-electric-outline"),
        tile("price_interval", "Prijsinterval", "mdi:timer-outline"), tile("estimated_feed_in_per_year", "Terug per jaar", "mdi:solar-power"),
        head("Facturatievolumes", "mdi:counter"),
        tile("electricity_volume_for_invoicing", "Stroom", "mdi:flash"), tile("gas_volume_for_invoicing", "Gas", "mdi:fire"), tile("feed_in_volume_for_invoicing", "Terug", "mdi:solar-power"),
        head("Account", "mdi:account-outline"),
        tile("ere_certificate_status", "ERE-certificaten", "mdi:certificate-outline"), tile("trees", "Bomen", "mdi:tree"),
        tile("meter_reading_exports", "Exports", "mdi:file-export-outline"), tile("logged_in_devices", "Apparaten", "mdi:cellphone-lock"),
        tile("service_notice", "Servicemelding", "mdi:bell-alert-outline"),
        tile("active_friends", "Vrienden", "mdi:account-multiple-plus-outline"),
        tile("grid_congestion_consent", "Netcongestie", "mdi:transmission-tower-off"),
        tile("invoicing_volume_updates", "Aanpassingen", "mdi:history"),
        head("Handige links", "mdi:link-variant"),
        md("{% set l = state_attr('" + P + "frank_links','links') or [] %}{% for x in l %}- [{{ x.label }}]({{ x.url }}){{ ' · ' ~ x.subtitle if x.subtitle else '' }}\n{% endfor %}"),
        head("Instellingen", "mdi:cog-outline"),
        tile("write_access", "Schrijftoegang", "mdi:pencil-lock-outline", tap_action={"action": "navigate", "navigation_path": "/config/integrations/integration/frank_energie_insights"})),
]
smart = [
    sec(head("Slim terugleveren (zon)", "mdi:solar-panel-large"),
        tile("smart_feed_in_result_this_month", "Resultaat maand", "mdi:trophy-outline"), tile("smart_feed_in_savings_this_month", "Besparing", "mdi:piggy-bank-outline"),
        tile("smart_feed_in_bonus_this_month", "Bonus", "mdi:gift-outline"), tile("fed_back_this_month", "Teruggeleverd", "mdi:transmission-tower-import"),
        tile("smart_feed_in_result_total", "Totaal", "mdi:chart-line"), tile("solar_system_status", "Omvormer", "mdi:solar-power-variant"),
        tile("solar_capacity", "Paneelvermogen", "mdi:solar-panel", visibility=vis("solar_capacity")), tile("solar_yearly_estimate", "Jaarschatting", "mdi:calendar-sync", visibility=vis("solar_yearly_estimate")),
        tile("smart_feed_in_result_yesterday", "Gisteren", "mdi:calendar-today"),
        {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": "24h", "span": {"start": "day", "offset": "-1d"},
         "header": {"show": True, "title": "Teruglevering gisteren per kwartier", "show_states": False},
         "apex_config": {"chart": {"height": 220, "width": "100%"}, "plotOptions": {"bar": {"columnWidth": "90%", "borderRadius": 2}}, "legend": {"show": True}, "dataLabels": {"enabled": False},
                         "stroke": {"width": [0, 2]}, "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "HH:mm"}},
                         "yaxis": {"decimalsInFloat": 2}},
         "yaxis": [{"id": "kwh", "decimals": 2, "min": 0}, {"id": "price", "opposite": True, "decimals": 3}],
         "series": [{"entity": P + "smart_feed_in_result_yesterday", "name": "Opgewekt", "type": "column", "color": "#f5c518", "yaxis_id": "kwh",
                     "data_generator": "return (entity.attributes.intervals||[]).map(d=>[new Date(d.start).getTime(), d.generated]);"},
                    {"entity": P + "smart_feed_in_result_yesterday", "name": "Prijs", "type": "line", "color": "#4f8cff", "yaxis_id": "price", "float_precision": 3,
                     "data_generator": "return (entity.attributes.intervals||[]).map(d=>[new Date(d.start).getTime(), d.price]);"}]},
        {"type": "custom:apexcharts-card", "grid_options": FULL, "graph_span": "31d", "header": {"show": True, "title": "Resultaat per dag (€)", "show_states": False},
         "apex_config": {"chart": {"height": 220, "width": "100%"}, "plotOptions": {"bar": {"columnWidth": "70%", "borderRadius": 3}}, "legend": {"show": False}, "dataLabels": {"enabled": False},
                         "xaxis": {"type": "datetime", "labels": {"datetimeUTC": False, "format": "d MMM"}}},
         "series": [dgen("fed_back_this_month", "Resultaat", "result", "column", "#f5c518")]}),
    sec(head("Slimme functies van je account", "mdi:lightning-bolt-circle"),
        tile("smart_feed_in", "Slim terugleveren", "mdi:solar-power"), tile("smart_battery_trading", "Slim accu", "mdi:home-battery"),
        tile("smart_charging", "Slim laden", "mdi:ev-station"), tile("smart_heating_cooling", "Slim verwarmen", "mdi:heat-pump"), tile("smart_pool", "Slim zwembad", "mdi:pool"),
        md("Apparaten (accu, laadpaal, auto, warmtepomp, zwembad) verschijnen vanzelf als eigen apparaat zodra Frank ze voor je account activeert."),
        md("**" + TX["brands"] + "**\n\n" + "\n\n".join(
            f"{{% set b = state_attr('{P}{e}','supported_brands') or [] %}}{{% if b %}}*{lbl}:* {{{{ b | join(', ') }}}}{{% endif %}}"
            for e, lbl in (("smart_battery_trading", TX["battery"]), ("smart_heating_cooling", TX["hvac"]), ("smart_feed_in", TX["pv"]))))),
]
EN = {'Aanpassingen': 'Changes', 'Stroomprijs per uur (all-in)': 'Electricity price/hour (all-in)', 'Goedkoopst': 'Cheapest', 'Duurst': 'Priciest', 'Gem. vandaag': 'Avg. today', 'Gem. morgen': 'Avg. tomorrow', 'Zon deze maand': 'Solar this month', 'Stroomdata': 'Electricity data', 'Gasdata': 'Gas data', 'Terug per jaar': 'Feed-in/year', 'Vrienden': 'Friends', 'Netcongestie': 'Grid congestion', 'Volume-wijzigingen': 'Volume changes', 'Handige links': 'Useful links', 'Paneelvermogen': 'Panel capacity', 'Jaarschatting': 'Yearly estimate', 'Resultaat gisteren': 'Result yesterday', 'Teruglevering gisteren per kwartier': 'Feed-in yesterday per quarter hour', 'Opgewekt': 'Generated', 'Prijs': 'Price', 'Geschiedenis (statistieken)': 'History (statistics)', 'Account': 'Account', 'All-in': 'All-in', 'All-in nu': 'All-in now', 'All-in prijs per uur': 'All-in price per hour', 'Alle facturen': 'All invoices', 'Apparaten (accu, laadpaal, auto, warmtepomp, zwembad) verschijnen vanzelf als eigen apparaat zodra Frank ze voor je account activeert.': 'Devices (battery, charger, car, heat pump, pool) appear automatically as their own device as soon as Frank activates them for your account.', 'Berichten': 'Messages', 'Besparing': 'Savings', 'Bomen': 'Trees', 'Bonus': 'Bonus', 'Btw': 'VAT', 'Contract': 'Contract', 'Data compleet': 'Data complete', 'Deze maand': 'This month', 'Duurst vandaag': 'Most expensive today', 'ERE-certificaten': 'ERE certificates', 'Energiebelasting': 'Energy tax', 'Exports': 'Exports', 'Facturatievolumes': 'Invoicing volumes', 'Facturen': 'Invoices', 'Frank Energie': 'Frank Energie', 'Gas': 'Gas', 'Gas (all-in)': 'Gas (all-in)', 'Gas all-in': 'Gas all-in', 'Gas €': 'Gas €', 'Gasdata binnen': 'Gas data arrived', 'Gaskosten': 'Gas cost', 'Gaskosten gisteren per uur (€)': 'Gas cost yesterday per hour (€)', 'Gasprijs nu': 'Gas price now', 'Gasprijs per uur': 'Gas price per hour', 'Gemiddeld morgen': 'Average tomorrow', 'Gemiddeld vandaag': 'Average today', 'Gemiddelde Marktprijs+ per uur gisteren': 'Average market price+ per hour yesterday', 'Geschat terug/jaar': 'Est. feed-in/year', 'Gewogen gemiddelde prijs': 'Weighted average price', 'Gisteren': 'Yesterday', 'Goedkoopst vandaag': 'Cheapest today', 'Het moment waarop je energie verbruikt bepaalt je gemiddelde prijs. Gemiddelde Marktprijs+ gisteren, gewogen naar jouw verbruik.': 'When you use energy determines your average price. Average market price+ yesterday, weighted by your usage.', 'Hoog': 'High', 'Hoogste': 'Highest', 'Huidige': 'Current', 'Ingegaan': 'Started', 'Apparaten': 'Devices', 'Inkoopopslag': 'Sourcing markup', 'Instellingen': 'Settings', 'Inzichten': 'Insights', 'Jouw energie': 'Your energy', 'Komende': 'Upcoming', 'Kosten per dag: verwacht en werkelijk': 'Cost per day: expected and actual', 'Laag': 'Low', 'Laagste': 'Lowest', 'Marktprijs': 'Market price', 'Marktprijs+': 'Market price+', 'Marktprijs+ en all-in': 'Market price+ and all-in', 'Marktprijs+ nu': 'Market+ now', 'Meter': 'Meter', 'Netbeheerder': 'Grid operator', 'Netto kosten': 'Net cost', 'Normaal': 'Normal', 'Nu': 'Now', 'Omvormer': 'Inverter', 'Opbouw stroomprijs nu': 'Electricity price breakdown now', 'Prijsinterval': 'Price interval', 'Prijzen': 'Prices', 'Product': 'Product', 'Resultaat': 'Result', 'Resultaat maand': 'Result this month', 'Resultaat per dag (€)': 'Result per day (€)', 'Schrijftoegang': 'Write access', 'Servicemelding': 'Service notice', 'Slim accu': 'Smart battery', 'Slim laden': 'Smart charging', 'Slim terugleveren': 'Smart feed-in', 'Slim terugleveren (maand)': 'Smart feed-in (month)', 'Slim terugleveren (zon)': 'Smart feed-in (solar)', 'Slim verwarmen': 'Smart heating', 'Slim zwembad': 'Smart pool', 'Slimme functies van je account': 'Smart features of your account', 'Straks': 'Next', 'Stroom': 'Electricity', 'Stroom (all-in)': 'Electricity (all-in)', 'Stroom €': 'Electricity €', 'Stroomdata binnen': 'Electricity data arrived', 'Stroomkosten': 'Electricity cost', 'Stroomprijs per uur (all-in, vandaag en morgen)': 'Electricity price per hour (all-in, today and tomorrow)', 'Stroomverbruik': 'Electricity usage', 'Termijnbedrag': 'Installment', 'Terug': 'Feed-in', 'Teruggeleverd': 'Fed back', 'Teruglevering': 'Feed-in', 'Totaal': 'Total', 'Vandaag': 'Today', 'Verbruik gisteren per uur (kWh)': 'Usage yesterday per hour (kWh)', 'Verschil': 'Difference', 'Verwacht': 'Expected', 'Vorige': 'Previous', 'Waar betaal je voor?': 'What are you paying for?', 'Werkelijk': 'Actual', 'Werkelijke kosten gisteren per uur (€)': 'Actual cost yesterday per hour (€)', 'Zon en slim': 'Solar and smart'}

def tr(o):
    """English build: translate every label that has an entry (exact match)."""
    if isinstance(o, dict):
        return {k: tr(v) for k, v in o.items()}
    if isinstance(o, list):
        return [tr(x) for x in o]
    return EN.get(o, o) if isinstance(o, str) and "{{" not in o else o

mk = lambda t, p, i, s: {"title": t, "path": p, "icon": i, "type": "sections", "max_columns": 2, "sections": s}
cfg = {"title": "Frank Energie", "views": [mk("Vandaag", "overzicht", "mdi:home-lightning-bolt", today), mk("Prijzen", "prijzen", "mdi:chart-bar", prices),
       mk("Inzichten", "inzichten", "mdi:chart-areaspline", insights), mk("Facturen", "facturen", "mdi:file-document-outline", invoices), mk("Zon en slim", "slim", "mdi:solar-power", smart)]}
if LANG == "en":
    cfg = tr(cfg)
import os
_dir = pathlib.Path(os.environ["DASHBOARD_OUT"]) if os.environ.get("DASHBOARD_OUT") else pathlib.Path(__file__).parent
out = _dir / ("frank-energie.json" if LANG == "nl" else "frank-energie.en.json")
out.write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
print("views:", [v["path"] for v in cfg["views"]], len(out.read_text()), "bytes")
