// Renders assets/img/og-card.png (1200×630 link-preview image) from the built
// profile data, using the site's own stylesheet. Run after scripts/build.py:
//   node scripts/og_card.js
const path = require('path');
const fs = require('fs');
const { chromium } = require('playwright');

const root = path.resolve(__dirname, '..');
const src = fs.readFileSync(path.join(root, 'assets/data/profile.js'), 'utf8');
const D = JSON.parse(src.slice(src.indexOf('{'), src.lastIndexOf('}') + 1));
const M = D.metrics;
const fmt = (n) => n.toLocaleString('en-US');

// citations-per-year area for the right-hand panel
const rows = M.citations_by_year.filter((r) => r.year < M.partial_year);
const W = 420, H = 150, max = Math.max(...rows.map((r) => r.total));
const pts = rows.map((r, i) => [(i / (rows.length - 1)) * W, H - (r.total / max) * (H - 8)]);
const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('');
const area = line + `L${W},${H}L0,${H}Z`;

const html = `<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="file://${root}/assets/css/site.css">
<style>
  html, body { margin: 0; width: 1200px; height: 630px; overflow: hidden; background: var(--page); }
  .og { box-sizing: border-box; width: 1200px; height: 630px; padding: 64px 72px; display: grid; grid-template-columns: 1fr 440px; gap: 48px; align-items: center; }
  .eyebrow { margin: 0 0 18px; }
  h1 { font: 600 66px/1.05 var(--font-serif); margin: 0 0 18px; letter-spacing: -.02em; }
  .sub { font-size: 26px; line-height: 1.35; color: var(--ink-2); margin: 0; }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 44px; }
  .stats div { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; }
  .stats b { display: block; font: 600 38px/1.1 var(--font-sans); }
  .stats span { font-size: 16px; color: var(--ink-2); }
  .panel { align-self: center; background: var(--surface); border: 1px solid var(--border); border-radius: 20px; padding: 26px 10px 18px; box-shadow: var(--shadow); }
  .panel h2 { font: 600 18px/1.2 var(--font-sans); margin: 0 16px 4px; }
  .panel p { margin: 0 16px 18px; color: var(--ink-2); font-size: 15px; }
  .panel svg { display: block; width: 420px; height: 150px; }
  .yrs { display: flex; justify-content: space-between; margin: 8px 6px 0; color: var(--ink-2); font-size: 14px; }
</style></head><body>
<div class="og">
  <div>
    <p class="eyebrow">Research profile</p>
    <h1>${D.profile.name}</h1>
    <p class="sub">${D.profile.headline}</p>
    <div class="stats">
      <div><b>${M.articles}</b><span>peer-reviewed articles</span></div>
      <div><b>${fmt(M.sources.epmc.citations)}</b><span>citations (Europe PMC)</span></div>
      <div><b>${M.coauthors}</b><span>co-authors</span></div>
    </div>
  </div>
  <div class="panel">
    <h2>Citations per year</h2><p>Europe PMC citing articles</p>
    <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><path d="${area}" style="fill:var(--accent-wash)"/><path d="${line}" style="fill:none;stroke:var(--accent);stroke-width:2.5"/></svg>
    <div class="yrs"><span>${rows[0].year}</span><span>${rows[rows.length - 1].year}</span></div>
  </div>
</div></body></html>`;

(async () => {
  const tmp = path.join(root, '.cache', 'og-card.html');
  fs.mkdirSync(path.dirname(tmp), { recursive: true });
  fs.writeFileSync(tmp, html);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  await page.goto('file://' + tmp);
  await page.waitForTimeout(300);
  const out = path.join(root, 'assets/img/og-card.png');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  await page.screenshot({ path: out });
  await browser.close();
  console.log('wrote', path.relative(root, out));
})();
