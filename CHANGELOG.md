# Changelog

## 0.7.2
- Invoices card: one continuous list, strictly newest first (by period, then by issue date); the current and upcoming invoices are labelled in place instead of being pulled out of order.
- Settings page: three groups with help text under every field, shorter labels, a collapsed group for update frequency. Fixed `Translation error: UNCLOSED_TAG` (a `<config>` in a translation); a test now rejects markup in translations.
- Every service field has a name and description in English and Dutch.
- Diagnostics: no longer contain the address id (found by the settings audit); they now show the options and the update intervals; a scrubber replaces the address id and login in every value.
- Audits for the settings (`tests/settings_audit.js`, `scripts/audit_settings_live.py`).

## 0.7.1
- Invoices card: one button per invoice (Read when it is in Home Assistant, Fetch when not), sorted by the period an invoice is for (credit invoice under its regular invoice, year groups by period), clearer icons with a label. Card tests check order and one-button-per-row.

## 0.7.0
- Statistics import for the Energy dashboard: hourly usage and costs, backfill, rolling re-check, idempotent; service `import_statistics`.
- Cheapest 2/3/4-hour window sensors; two blueprints (price threshold, cheapest window).
- More of what the app shows: friends and rewards, grid-congestion consent, solar panel capacity, smart feed-in per quarter hour,
  invoicing-volume updates, links, supported brands and open connect requests.
- Typed services for battery settings, HVAC temperature bounds and invoicing volumes (shapes read from the app, unverified on a device).
- Integration icon and logo (light and dark, 1x and 2x).
- The invoices card is served from `<config>/www` (`/local/...`) so it is available directly after a restart; the old integration path only exists once the integration has loaded (an app opened during a restart showed a configuration error).
- Charge settings (`update_charge_settings`) and `set_smart_charging` services; HVAC mode.
- Reconfigure flow; automated UI audit (`tests/ui_audit.js`); dashboard tests (every entity exists, English build has no Dutch).

## 0.6.0
- Invoice PDF cache (`<config>/frank_invoices`): atomic writes, completeness check, re-fetch when the total changes, one lock per file.
- "Downloaded" (you pressed download) is tracked separately from "cached"; the card only offers to read downloaded invoices.
- Dutch labels for raw states (`label_nl` attribute), translated enum states, bilingual dashboard (nl/en) and bilingual invoices card.
- Removed the unused month-summary request.

## 0.5.0
- Settings page (Configure): four write categories (all off by default), auto-cache invoices, update intervals.
- Invoices: "download all" as a zip.

## 0.4.0
- Invoices card with view and download (signed, authenticated HA links), `save_invoices`, select for the price interval (off by default), buttons, inbox messages.

## 0.3.0
- Prices with components and level, contract details, smart devices (battery, HVAC, pool, EV; synthetic tests only), services including `call_operation` (153 bundled operations), 4-view dashboard.

## 0.2.0
- Account sensors: invoices, volumes, advance payment, smart feed-in and PV, average prices.

## 0.1.0
- Usage and costs for yesterday, month costs expected vs actual.
