// Renders the invoices card in node (no browser) and prints one JSON line per scenario.
const fs = require('fs'); const src = fs.readFileSync(process.argv[2], 'utf8');
global.HTMLElement = class { attachShadow() { this.shadowRoot = { innerHTML: '', querySelectorAll: () => [] }; return this.shadowRoot; } };
global.customElements = { define() {} }; global.window = { customCards: [] }; global.document = {};
eval(src.replace('customElements.define("frank-invoices-card", FrankInvoicesCard);', 'global.CardClass=FrankInvoicesCard;'));
const inv = (id, date, period, total, cached) => ({ id, date, period, total, cached, downloaded: false });
const LIST = [  // deliberately in a bad order (by id), with credit invoices and a period that crosses the invoice year
  inv('a', '2026-10-22', 'September 2026', -1.36, true), inv('b', '2026-09-11', 'Oktober 2026', 288.31, true),
  inv('c', '2026-08-11', 'September 2026', 207.41, false), inv('d', '2025-12-11', 'Januari 2026', 288.83, true),
  inv('e', '2025-11-19', 'December 2025', 291.60, true), inv('f', '2026-11-11', 'December 2026', 537.83, true),
  inv('g', '2026-10-11', 'November 2026', 411.14, true), inv('h', '2026-09-25', 'Augustus 2026', -1.74, true), inv('i', '2026-07-11', 'Augustus 2026', 175.28, true),
];
for (const lang of ['nl', 'en']) for (const scenario of ['full', 'empty']) {
  const c = new CardClass(); c.setConfig({ entity: 'sensor.x', language: lang });
  c.hass = { language: 'en-GB', states: { 'sensor.x': { last_updated: 'a', state: '9', attributes: { entry_id: 'e', current_id: 'g', upcoming_id: 'f', invoices: scenario === 'full' ? LIST : [] } } } };
  const html = c.shadowRoot.innerHTML;
  const rows = [...html.matchAll(/<div class="row">([\s\S]*?)<\/div>\s*<\/div>/g)].map((m) => m[1]);
  const sequence = html.split('<div class="row').slice(1).map((chunk) => {
    const title = (chunk.match(/<div class="t">([^<]+)<\/div>/) || [])[1];
    const chips = [...chunk.matchAll(/<span class="chip (\w+)">/g)].map((m) => m[1]);
    return title + (chips.length ? ' [' + chips.join(',') + ']' : '');
  });
  const headings = [...html.matchAll(/<h3>([^<]+)<\/h3>/g)].map((m) => m[1]);
  const actions = [...html.matchAll(/data-action="(read|fetch)"/g)].map((m) => m[1]);
  const perRow = html.split('<div class="row">').slice(1).map((chunk) => (chunk.split('<h3>')[0].match(/data-action="(read|fetch)"/g) || []).length);
  console.log(JSON.stringify({ lang, scenario, unresolved: (html.match(/\$\{[^}]*\}|undefined|NaN|\[object/g) || []).length, sequence, headings, actions, perRow, zip: html.includes('data-action="zip"') }));
}
