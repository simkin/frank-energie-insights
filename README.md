<p align="center"><img src="custom_components/frank_energie_insights/brand/logo@2x.png" alt="Frank Energie Insights" width="320"></p>

# Frank Energie Insights (unofficial)

Home Assistant integration that brings what the Frank Energie app does into Home Assistant: **usage and costs,
prices per hour with their components, invoices and contract details, smart feed-in (solar), smart devices
(battery, heating/cooling, pool, EV charging)** and every other operation of the app as a **service**.

> **Status: 0.7.2.** Everything that works for a Dutch account with solar panels is verified live (83 entities).
> Smart battery, HVAC, pool and EV charging are built from the operation descriptions and tested with synthetic
> data only, because the test account does not have those devices. Writes were verified once with a harmless call (`InboxMarkMessagesAsRead` with an empty list: success); all other changing
> operations were **not executed** against a real account. The safeguards (write categories, `confirm: true`, blocked
> operations, variable validation) were tested.

## Sensors

| Group | What you get |
|---|---|
| **Usage and costs** | yesterday's usage, cost and net cost per category; month expected vs actual vs difference (with per-day attributes for charts); time when Frank's data arrived |
| **Prices** | all-in price now, next slot, lowest/highest/average today, average tomorrow, cheapest and most expensive moment, for electricity and gas; full slot list as attribute (for charts); components of the electricity price (market, VAT, sourcing markup, energy tax) |
| **Invoices and contract** | previous/current/upcoming invoice, advance payment, list of all invoices (attribute), contract product and start date, grid operator, meter type, price interval (hour or quarter hour), estimated feed-in, yearly invoicing volumes |
| **Smart feed-in (solar)** | result, savings, bonus and fed-back energy this month with per-day attribute, total result, inverter status |
| **Smart features** | whether feed-in, battery trading, charging, heating/cooling and pool are active / available / not available for the account |
| **Smart devices** | appear as their own devices when Frank activates them: battery level and results, HVAC status/results, pool status, EV charger and vehicle state of charge, charging, plugged in, smart-charging on/off |
| **Invoices in HA** | a Lovelace card (`custom:frank-invoices-card`) lists invoices like the app (featured, upcoming, older by year, discount invoices marked) with **View** (new tab) and **Download**; PDFs are fetched fresh from Frank through an authenticated, signed HA link; **every PDF is cached** in `<config>/frank_invoices` the first time it is fetched (viewing, downloading, zip and auto-save all use the cache first, so Frank is asked once per invoice; incomplete files are repaired and an invoice whose total changed is fetched again); the card shows **one button per invoice**: *Read* when the PDF is already in Home Assistant, *Fetch* when it still has to be fetched from Frank (and is then kept); invoices are sorted by the period they are for, with a credit invoice directly under its regular invoice; *All as zip* returns all invoices as one zip; button/service `save_invoices` archives all PDFs in `<config>/frank_invoices` |
| **Cheapest windows** | the cheapest consecutive 2, 3 and 4 hours from now (start, end, average, *active* flag), for automations |
| **Statistics** | hourly usage and costs imported as long-term statistics for the **Energy dashboard** (see below) |
| **Account** | unread messages, service notice, trees, ERE certificate status, logged-in devices, meter reading exports |

Price sensors read cached slots and update at every quarter hour without extra requests.
Request volume: about 20 requests per hour in total.

## Services

| Service | Purpose |
|---|---|
| `frank_energie_insights.call_operation` | run **any** operation of the app (153 are bundled: all reads and writes except login, password, e-mail, phone, address, push tokens, legal consent and similar). Variables are validated against the operation, `siteReference` is filled in, writes need `confirm: true`. Returns the data. |
| `get_invoice_pdf_url` | short-lived download link for an invoice |
| `set_price_resolution` | switch between hourly (`PT60M`) and quarter-hourly (`PT15M`) prices. **Changes how you are billed.** |
| `save_invoices` | put invoice PDFs in the cache `<config>/frank_invoices` (skips cached, unchanged files; `force: true` refreshes) |
| `import_statistics` | import hourly usage and costs as statistics (`days`, `full`) |
| `update_battery_settings`, `update_hvac_temperatures`, `update_invoicing_volumes` | typed changes that start from the current values (request shapes read from the app, **not verified on a device**; need the *smart* / *billing* write category) |
| `mark_messages_read`, `create_meter_export`, `delete_meter_export`, `get_meter_export_url`, `set_power_peak_limit` | the matching app actions |

Everything else the app can change on smart devices (battery mode, charge settings, heating limits, pool hours,
connecting or removing devices) is reachable with `call_operation`; see `docs/operation-status.md` for the list and
`custom_components/frank_energie_insights/operations.json` for the exact variables of each operation.

## Settings (Configure button)

Settings > Devices & services > Frank Energie Insights > the cog next to the entry. Three groups, each field with its own help text:

| Group | Setting | Default |
|---|---|---|
| **Allow changes at Frank** | Contract and billing (price interval, invoicing volumes, certificates, wallets) | off |
| | Smart devices (battery, charging, heating/cooling, pool, solar) | off |
| | Messages and exports | off |
| | Account (log out other devices) | off |
| **Invoices and Energy dashboard** | Save new invoices automatically in the folder `frank_invoices` of your config folder | off |
| | Import usage and costs for the Energy dashboard | on |
| | Days to import the first time (1 to 365) | 60 |
| **Update frequency** (collapsed) | Account and invoices / prices / smart devices, in minutes | 60 / 30 / 15 |

Every changing operation belongs to one of the four groups and is refused until its group is on, even with `confirm: true`.
Reading always works. The sensor *Write access* shows what is currently allowed. The download link of the diagnostics contains the
options and the active update intervals (address, e-mail and tokens are scrubbed).

## Controls (entities)

`select` price interval (PT15M/PT60M, **disabled by default** because it changes billing), `button` mark messages as read, `button` save invoices.

## Dashboard

`dashboards/frank-energie.json` (generated by `dashboards/build_dashboard.py`) is a ready-made dashboard modelled on the app: Vandaag (price now with level, colour-coded hourly price chart for today and tomorrow, month and invoice cards), Prijzen (all-in vs market price+, gas, price breakdown), Inzichten (yesterday's costs and usage per hour, month costs per day, weighted average price), Facturen (invoices card, contract), Zon en slim. The invoices card needs its resource: **`/local/frank_energie_insights/frank-invoices-card.js?v=0.7.2`** (type *JavaScript module*; Settings > Dashboards > Resources). The integration keeps this copy in `<config>/www` up to date. Do not use the `/frank_energie_insights_static/...` path as the resource: it only exists once the integration has loaded, so an app that opens a dashboard during a restart would show a configuration error instead of the card. Raise the `?v=` number after an update to make phones fetch the new file. It uses tile cards and [apexcharts-card](https://github.com/RomRider/apexcharts-card) for the charts.

## Icon

Original artwork (a lightning bolt over rising bars, deliberately not in Frank's own branding: this is an unofficial integration). Home Assistant picks up `brand/icon.png` and `brand/logo.png` (with `@2x` and `dark_` variants) automatically. Sources: `brand-src/icon.svg`; regenerate the PNGs with `node brand-src/render.js custom_components/frank_energie_insights/brand`.

## Languages

Entity names and states follow the Home Assistant language (English and Dutch included). The dashboard comes in two builds:
`dashboards/frank-energie.json` (Dutch, shows Dutch labels for raw states through the `label_nl` attribute) and
`dashboards/frank-energie.en.json` (English). Regenerate with `python dashboards/build_dashboard.py nl|en`. The invoices card
takes `language: nl|en` (default: the HA language).

## Documentation

`docs/operations-coverage.md` (all 177 operations of the app: where used, verified, ported), `docs/write-operations.md`,
`docs/app-parity.md` (per screen), `docs/feature-map.md`, `docs/operation-status.md`.

## Install

**Requirements:** Home Assistant 2026.9 or newer, a Frank Energie account (e-mail and password of the app). For the
dashboard: [apexcharts-card](https://github.com/RomRider/apexcharts-card) (HACS → Frontend).

### 1. Get the code

**With HACS (recommended)**

1. HACS → ⋮ → *Custom repositories*.
2. Repository `https://github.com/simkin/frank-energie-insights`, type *Integration* → *Add*.
3. Search for *Frank Energie Insights* in HACS → *Download*.

HACS then also offers updates.

**Manually**

```sh
git clone https://github.com/simkin/frank-energie-insights.git
cp -r frank-energie-insights/custom_components/frank_energie_insights <config>/custom_components/
```

`<config>` is the HA configuration folder (`/config` in the SSH add-on, `\\<ha-ip>\config` over Samba).
Use `cp`, not `rsync`, on a Samba mount.

### 2. Add the integration

1. Restart Home Assistant (*Settings → System → ⏻ → Restart*). New Python code is only loaded on restart.
2. *Settings → Devices & services → Add integration → Frank Energie Insights*.
3. Log in with your Frank e-mail and password and pick the address (only asked when the account has more than one).
4. The sensors appear as `sensor.frank_insights_*` within a minute; invoices and contract data follow on the first
   account refresh.
5. Optional: open *Configure* on the integration to allow changes at Frank, auto-save invoices or change the
   Energy-dashboard import (see [Settings](#settings-configure-button)). Everything that changes something at Frank is off by default.

### 3. Dashboard (optional)

1. Add the resource *Settings → Dashboards → ⋮ → Resources → Add*:
   URL `/local/frank_energie_insights/frank-invoices-card.js?v=0.7.2`, type *JavaScript module*.
2. *Settings → Dashboards → Add dashboard → New dashboard from scratch*, open it, *⋮ → Edit → ⋮ → Raw configuration
   editor*, and paste the contents of `dashboards/frank-energie.json` (Dutch) or `dashboards/frank-energie.en.json` (English).

### 4. Energy dashboard (optional)

With *Import usage and costs* on (default), the statistics `frank_energie_insights:*` appear under
*Settings → Dashboards → Energy* as consumption sources and cost statistics. The first import covers 60 days.

### 5. Blueprints (optional)

Copy `blueprints/automation/frank_energie_insights/` to `<config>/blueprints/automation/` and restart; they then show up
under *Settings → Automations → Blueprints* (cheapest window, price threshold).

### Update

HACS: *Update* on the integration. Manually:

```sh
cd frank-energie-insights && git pull
cp -r custom_components/frank_energie_insights <config>/custom_components/
```

Restart Home Assistant, and raise the `?v=` number of the card resource so phones fetch the new card.

### Uninstall

Remove the integration under *Devices & services*, delete
`<config>/custom_components/frank_energie_insights`, the card resource and, if you want, `<config>/frank_invoices`. Imported statistics stay in the recorder; remove them under
*Developer tools → Statistics* if needed.

The **password is never stored**. Only the tokens are, and they are renewed automatically; if renewal fails,
Home Assistant asks for the password again. No personal data (e-mail, address, bank account) is requested
from the API for the sensors. The integration identifies itself as `ha-frank-energie-insights` and does not pose as
the mobile app. It runs next to the existing *Frank Energie* integration without sharing anything with it.

## Login

Settings > Devices & services > Frank Energie Insights: *Reconfigure* changes the e-mail or password of the same address; re-authentication is offered automatically when the tokens can no longer be renewed.

## Not ported, and why

Live usage today (Frank has no data for today), push notifications and biometrics (phone-specific), contract
change/moving/payments and account security (deliberately blocked), `CurrentPeriodSummary` and virtual wallets
(not supported in NL). See `docs/feature-map.md`.

## Audits

Three automated audits run against a live Home Assistant (they need Chromium and `playwright-core`; credentials come from the
environment, nothing is stored):

* `tests/ui_audit.js`: every dashboard view in three widths, light and dark: console errors, sideways scrolling, truncated text,
  error cards, unavailable tiles, empty charts.
* `tests/settings_audit.js`: the settings dialog in Dutch and English, phone and desktop, light and dark: every label and help text is on
  screen, no translation errors or raw keys, nothing truncated; `--edit-only` also types a value into the form.
* `scripts/audit_settings_live.py`: every setting is switched and its effect measured (write-category matrix, update intervals,
  statistics on/off and days, automatic invoice saving, diagnostics redaction), then the defaults are restored. Nothing here changes
  anything at Frank.

Not covered: the re-authentication step cannot be started from outside Home Assistant; its logic is the same as the reconfigure step, which is tested.

## Development

```sh
python -m venv .venv && .venv/bin/pip install pytest pytest-asyncio python-frank-energie==2026.11.13 python-dateutil
.venv/bin/python -m pytest
```

Pure logic (`models.py`, `operations.py`, `devices_model.py`) is tested without Home Assistant. `scripts/` has
the probes used for the live checks. See [NOTICE.md](NOTICE.md). Licence: MIT.
