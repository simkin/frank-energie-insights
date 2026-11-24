/* Audit of the integration's settings dialog in a real browser (needs a running Home Assistant).
   Usage: HA_URL=.. HA_USER=.. HA_PASS=.. node settings_audit.js [--edit]
   Checks, in Dutch and English, on phone and desktop width, light and dark: every label and help text from the translation
   files is on screen, no 'Translation error', no raw option keys, nothing truncated, no sideways scrolling.
   With --edit it also changes "Prices (minutes)" through the form and submits it (the caller verifies and restores). */
const { chromium } = require('playwright-core'); const fs = require('fs'); const path = require('path');
const URL = process.env.HA_URL || 'http://homeassistant.local:8123';
const TR = path.join(__dirname, '../custom_components/frank_energie_insights/translations');
const EDIT = process.argv.includes('--edit');
const EDIT_ONLY = process.argv.includes('--edit-only');
const combos = [];
for (const lang of ['en-GB', 'nl-NL']) for (const scheme of ['light', 'dark']) for (const width of [400, 900]) combos.push({ lang, scheme, width });
if (EDIT_ONLY) combos.splice(0, combos.length, { lang: 'en-GB', scheme: 'light', width: 900 });

const texts = (lang) => JSON.parse(fs.readFileSync(path.join(TR, lang.startsWith('nl') ? 'nl.json' : 'en.json'), 'utf8')).options.step.init;

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || '/root/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome', args: ['--no-sandbox'] });
  const problems = [];
  for (const c of combos) {
    const tag = `[${c.lang} ${c.scheme} ${c.width}px]`;
    const ctx = await browser.newContext({ locale: c.lang, colorScheme: c.scheme, viewport: { width: c.width, height: c.width < 600 ? 900 : 1100 } });
    const p = await ctx.newPage();
    await p.goto(`${URL}/config/integrations/integration/frank_energie_insights`, { waitUntil: 'networkidle' }); await p.waitForTimeout(2500);
    if (p.url().includes('auth')) { await p.fill('input[type="text"]', process.env.HA_USER); await p.fill('input[type="password"]', process.env.HA_PASS); await p.press('input[type="password"]', 'Enter'); await p.waitForTimeout(9000); }
    await p.goto(`${URL}/config/integrations/integration/frank_energie_insights`, { waitUntil: 'networkidle' }); await p.waitForTimeout(5000);
    const boxes = await p.evaluate(() => { const out = []; const walk = (r) => { for (const el of r.querySelectorAll('*')) { if (el.tagName === 'HA-ICON-BUTTON') { const b = el.getBoundingClientRect(); out.push({ x: Math.round(b.x + b.width / 2), y: Math.round(b.y + b.height / 2), label: el.label || el.getAttribute('aria-label') || '' }); } if (el.shadowRoot) walk(el.shadowRoot); } }; walk(document); return out; });
    const gear = boxes.find((b) => /onfigur/i.test(b.label) && b.x > 0);
    if (!gear) { problems.push(`${tag} no Configure button found`); await ctx.close(); continue; }
    await p.mouse.click(gear.x, gear.y); await p.waitForTimeout(3500);
    const t = texts(c.lang);
    // open every collapsed section
    for (const sec of Object.values(t.sections)) { const h = p.getByText(sec.name, { exact: true }).first(); if (await h.count()) { const open = await p.evaluate((name) => { const walk = (r) => { for (const e of r.querySelectorAll('ha-expansion-panel')) { if ((e.header || e.getAttribute('header') || '').trim() === name || (e.innerText || '').trim().startsWith(name)) return !!e.expanded; if (e.shadowRoot) { const x = walk(e.shadowRoot); if (x !== undefined) return x; } } for (const e of r.querySelectorAll('*')) if (e.shadowRoot) { const x = walk(e.shadowRoot); if (x !== undefined) return x; } }; return walk(document); }, sec.name); if (open === false) { await h.click(); await p.waitForTimeout(600); } } }
    await p.waitForTimeout(800);
    const r = await p.evaluate(() => {
      // only the settings dialog itself: the page behind it is Home Assistant's own
      const findDialog = (root) => { for (const el of root.querySelectorAll('*')) { if (el.tagName === 'DIALOG-DATA-ENTRY-FLOW') return el; if (el.shadowRoot) { const x = findDialog(el.shadowRoot); if (x) return x; } } return null; };
      const dlg = findDialog(document.querySelector('home-assistant').shadowRoot);
      if (!dlg) return { text: '', trunc: ['dialog not found'], overflowX: false };
      const all = []; const trunc = [];
      const walk = (root) => { for (const el of root.querySelectorAll('*')) { const cs = getComputedStyle(el); if (el.clientWidth > 0 && cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1) trunc.push(((el.innerText || el.textContent || '').trim().slice(0, 50)) || `<${el.tagName.toLowerCase()}>`); if (el.shadowRoot) { all.push(el.shadowRoot.textContent || ''); walk(el.shadowRoot); } } };
      all.push(dlg.shadowRoot.textContent || ''); walk(dlg.shadowRoot);
      const box = dlg.getBoundingClientRect();
      return { text: all.join(' ').replace(/\s+/g, ' '), trunc, overflowX: document.scrollingElement.scrollWidth > window.innerWidth + 1 || box.right > window.innerWidth + 2 };
    });
    const norm = (s) => s.replace(/\s+/g, ' ').trim();
    const wanted = [t.title, t.description];
    for (const sec of Object.values(t.sections)) { wanted.push(sec.name, sec.description, ...Object.values(sec.data), ...Object.values(sec.data_description)); }
    for (const w of wanted) if (!norm(r.text).includes(norm(w))) problems.push(`${tag} missing on screen: "${norm(w).slice(0, 70)}"`);
    if (/Translation error|UNCLOSED|undefined|\[object/i.test(r.text)) problems.push(`${tag} translation error text on screen`);
    const raw = r.text.match(/\b(write|interval|auto|statistics|import)_[a-z_]+\b/g); if (raw) problems.push(`${tag} raw option key on screen: ${[...new Set(raw)].join(', ')}`);
    for (const x of new Set(r.trunc)) problems.push(`${tag} truncated: "${x}"`);
    if (r.overflowX) problems.push(`${tag} sideways scrolling`);
    await p.screenshot({ path: `settings-${c.lang}-${c.scheme}-${c.width}.png` });
    if ((EDIT || EDIT_ONLY) && c.lang === 'en-GB' && c.scheme === 'light' && c.width === 900) {
      const label = t.sections.refresh.data.interval_prices;
      const handle = await p.evaluateHandle((lab) => {
        const deepInput = (root) => { for (const el of root.querySelectorAll('*')) { if (el.tagName === 'INPUT') return el; if (el.shadowRoot) { const x = deepInput(el.shadowRoot); if (x) return x; } } return null; };
        const walk = (root) => { for (const el of root.querySelectorAll('*')) {
          if (['HA-INPUT', 'HA-TEXTFIELD'].includes(el.tagName) && String(el.label || '').includes(lab)) { const inp = (el.shadowRoot && deepInput(el.shadowRoot)) || el.querySelector('input'); if (inp) return inp; }
          if (el.shadowRoot) { const x = walk(el.shadowRoot); if (x) return x; } } return null; };
        return walk(document); }, label);
      const input = handle.asElement();
      if (!input) { problems.push(`${tag} could not find the field "${label}" to edit`); } else {
        await input.fill('45'); await input.dispatchEvent('change'); await p.waitForTimeout(500);
        const btn = p.getByText(/Submit|Verzenden/).first(); await btn.click();
      }
      await p.waitForTimeout(4000); console.log('EDIT_SUBMITTED');
    }
    console.log(`${tag} checked ${wanted.length} texts`);
    await ctx.close();
  }
  await browser.close();
  console.log(`\n${combos.length} combinations, ${problems.length} problem(s)`); problems.forEach((x) => console.log(' -', x));
  process.exit(problems.length ? 1 : 0);
})();
