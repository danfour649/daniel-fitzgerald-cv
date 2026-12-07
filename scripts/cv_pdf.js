// Prints the page's conventional-CV layout (the print stylesheet) to
// files/Daniel-Fitzgerald-Academic-CV-long-form.pdf, publications newest first.
// Run after scripts/build.py:   node scripts/cv_pdf.js
const path = require('path');
const { chromium } = require('playwright');

const root = path.resolve(__dirname, '..');
const out = path.join(root, 'files', 'Daniel-Fitzgerald-Academic-CV-long-form.pdf');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.join(root, 'index.html') + '?sort=newest');
  await page.waitForFunction(() => document.body.classList.contains('ready'));
  const name = await page.evaluate(() => window.PROFILE.profile.name);
  await page.emulateMedia({ media: 'print' });
  await page.pdf({
    path: out,
    format: 'Letter',
    preferCSSPageSize: true,
    displayHeaderFooter: true,
    headerTemplate: '<span></span>',
    footerTemplate: `<div style="width:100%;font:8px Helvetica,Arial,sans-serif;color:#666;padding:0 14mm;display:flex;justify-content:space-between">
      <span>${name} — Curriculum vitae</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`,
  });
  await browser.close();
  console.log('wrote', path.relative(root, out));
})();
