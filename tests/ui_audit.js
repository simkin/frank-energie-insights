/* Automated audit of the Frank dashboard in a real browser (needs a running Home Assistant).
   Usage: HA_URL=http://host:8123 HA_USER=.. HA_PASS=.. node ui_audit.js [dashboard-path] [language-note]
   Fails (exit 1) on: console errors, page errors, HTTP errors, horizontal overflow, truncated text, error cards,
   tiles showing unavailable/unknown, charts that rendered nothing. */
const { chromium } = require('playwright-core');
const URL = process.env.HA_URL || 'http://homeassistant.local:8123';
const BASE = process.argv[2] || 'frank-energie';
const VIEWS = (process.env.HA_VIEWS || 'overzicht,prijzen,inzichten,facturen,slim').split(',');
const WIDTHS = (process.env.HA_WIDTHS || '400,820,1400').split(',').map(Number);
const SCHEMES = ['light', 'dark'];

// runs inside the page: walks every shadow root
const AUDIT = () => {
  const out = { truncated: [], errorCards: [], unavailable: [], emptyCharts: [], overflowX: false, cards: 0 };
  const walk = (root, fn) => { for (const el of root.querySelectorAll('*')) { fn(el); if (el.shadowRoot) walk(el.shadowRoot, fn); } };
  const text = (el) => (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ');
  walk(document, (el) => {
    const tag = el.tagName.toLowerCase();
    if (tag === 'hui-warning' || tag === 'hui-error-card' || tag === 'hui-warning-element') out.errorCards.push(text(el).slice(0, 90) || tag);
    if (['ha-card', 'hui-tile-card'].includes(tag)) out.cards++;
    if (tag === 'apexcharts-card') {
      const sr = el.shadowRoot; const svg = sr && sr.querySelector('svg.apexcharts-svg');
      const shapes = svg ? svg.querySelectorAll('.apexcharts-series path[d]:not([d=""]), .apexcharts-series rect, .apexcharts-pie path').length : 0;
      if (!svg || shapes === 0) out.emptyCharts.push((sr && text(sr).slice(0, 50)) || 'no svg');
    }
    const cs = getComputedStyle(el);
    if (el.clientWidth > 0 && cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1) out.truncated.push(text(el).slice(0, 60));
    if (tag === 'state-badge' || tag === 'ha-tile-info') {
      const t = text(el).toLowerCase();
      if (/(^|\s)(unavailable|unknown|niet beschikbaar)(\s|$)/.test(t) && !/niet beschikbaar$/.test(t)) out.unavailable.push(t.slice(0, 60));
    }
  });
  const se = document.scrollingElement; out.overflowX = se.scrollWidth > window.innerWidth + 1;
  return out;
};

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || '/root/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome', args: ['--no-sandbox'] });
  const problems = []; let checks = 0;
  for (const scheme of SCHEMES) {
    const ctx = await browser.newContext({ colorScheme: scheme, viewport: { width: 1400, height: 1000 } });
    const page = await ctx.newPage(); const consoleErrors = []; const httpErrors = [];
    page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 160)); });
    page.on('pageerror', (e) => consoleErrors.push('pageerror: ' + String(e).slice(0, 160)));
    page.on('response', (r) => { if (r.status() >= 400 && !/favicon|manifest|\.map$|\/api\/hassio|\/auth\/|translations/.test(r.url())) httpErrors.push(r.status() + ' ' + r.url().slice(0, 100)); });
    await page.goto(`${URL}/${BASE}/${VIEWS[0]}`, { waitUntil: 'networkidle' }); await page.waitForTimeout(2500);
    if (page.url().includes('auth')) {
      await page.fill('input[type="text"]', process.env.HA_USER); await page.fill('input[type="password"]', process.env.HA_PASS);
      await page.click('text=Log in'); await page.waitForTimeout(8000);
    }
    for (const w of WIDTHS) for (const v of VIEWS) {
      await page.setViewportSize({ width: w, height: 1000 });
      consoleErrors.length = 0; httpErrors.length = 0;
      await page.goto(`${URL}/${BASE}/${v}`, { waitUntil: 'networkidle' }); await page.waitForTimeout(9000);
      const r = await page.evaluate(AUDIT); checks++;
      const tag = `[${scheme} ${w}px ${v}]`;
      if (r.overflowX) problems.push(`${tag} horizontal overflow`);
      for (const t of new Set(r.truncated)) problems.push(`${tag} truncated text: "${t}"`);
      for (const t of new Set(r.errorCards)) problems.push(`${tag} error card: ${t}`);
      for (const t of new Set(r.unavailable)) problems.push(`${tag} unavailable/unknown shown: ${t}`);
      for (const t of r.emptyCharts) problems.push(`${tag} chart without data: ${t}`);
      for (const t of new Set(consoleErrors)) problems.push(`${tag} console: ${t}`);
      for (const t of new Set(httpErrors)) problems.push(`${tag} http: ${t}`);
      console.log(`${tag} cards=${r.cards} charts-empty=${r.emptyCharts.length} truncated=${new Set(r.truncated).size}`);
    }
    await ctx.close();
  }
  await browser.close();
  console.log(`\n${checks} checks, ${problems.length} problem(s)`);
  problems.forEach((p) => console.log(' -', p));
  process.exit(problems.length ? 1 : 0);
})();
