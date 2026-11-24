const { chromium } = require('playwright-core'); const fs = require('fs');
const svg = fs.readFileSync('icon.svg', 'utf8'); const OUT = process.argv[2];
const icon = (s) => `<html><body style="margin:0;background:transparent">${svg.replace('width="256" height="256"', `width="${s}" height="${s}"`)}</body></html>`;
const logo = (h, dark) => `<html><body style="margin:0;background:transparent;display:flex;align-items:center;gap:${h * 0.12}px;height:${h}px;width:${h * 2}px">
  <div style="width:${h * 0.78}px;height:${h * 0.78}px;margin-left:${h * 0.06}px">${svg.replace('width="256" height="256"', 'width="100%" height="100%"')}</div>
  <div style="font-family:'Helvetica Neue',Arial,sans-serif;line-height:1.05;color:${dark ? '#f1f5f9' : '#0f2a4a'}">
    <div style="white-space:nowrap;font-size:${h * 0.145}px;font-weight:700;letter-spacing:-0.01em">Frank Energie</div>
    <div style="white-space:nowrap;font-size:${h * 0.145}px;font-weight:300;color:${dark ? '#5eead4' : '#0f8b8d'}">Insights</div></div></body></html>`;
(async () => {
  const b = await chromium.launch({ executablePath: '/root/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome', args: ['--no-sandbox'] });
  const shot = async (html, w, h, file) => { const p = await b.newPage({ viewport: { width: w, height: h } }); await p.setContent(html); await p.screenshot({ path: `${OUT}/${file}`, omitBackground: true, clip: { x: 0, y: 0, width: w, height: h } }); await p.close(); };
  await shot(icon(256), 256, 256, 'icon.png'); await shot(icon(512), 512, 512, 'icon@2x.png');
  await shot(icon(256), 256, 256, 'dark_icon.png'); await shot(icon(512), 512, 512, 'dark_icon@2x.png');
  await shot(logo(128, false), 256, 128, 'logo.png'); await shot(logo(256, false), 512, 256, 'logo@2x.png');
  await shot(logo(128, true), 256, 128, 'dark_logo.png'); await shot(logo(256, true), 512, 256, 'dark_logo@2x.png');
  await b.close();
})();
