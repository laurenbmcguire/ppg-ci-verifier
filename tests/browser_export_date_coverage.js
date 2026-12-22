// Render the production export detail code with synthetic inputs and no providers.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');

const source = fs.readFileSync('web/spreadsheet-ui.js', 'utf8');
function between(start, end) {
  const left = source.indexOf(start);
  const right = source.indexOf(end, left);
  assert.ok(left >= 0 && right > left);
  return source.slice(left, right);
}

const script = `
  const node = id => document.getElementById(id);
  const make = (tag, text, cls) => {
    const item = document.createElement(tag);
    item.textContent = text;
    if (cls) item.className = cls;
    return item;
  };
  let detailVersion = 0, pending = false;
  const explanations = {};
  const possibleErrors = () => [];
  const baselinePanel = () => make('div', '');
  const aiPanel = () => make('div', '');
  const showDemoReview = () => {};
` + between('  const exportMatched', '  // ---- Pop-up') +
  between('  function sharepointPanel(', '  async function showDemoReview(') +
  '\nwindow.renderExportDetail = detail;';

(async function () {
  const browser = await chromium.launch({
    headless: true, executablePath: process.env.CHROMIUM_EXECUTABLE, args: ['--no-sandbox'],
  });
  try {
    for (const width of [1200, 390]) {
      const context = await browser.newContext({ viewport: { width, height: 820 }, offline: true });
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', err => errors.push(String(err)));
      await page.setContent('<main id="spreadsheet-detail"></main>');
      await page.addScriptTag({ content: script });
      const base = {
        filename: 'Synthetic.xlsx', version: 1, mapping_mode: 'adaptive',
        file_hash: 'synthetic', findings: [], record_count: 8,
        sharepoint: { status: 'match', matched_rows: 8, undated: { count: 12 } },
      };
      await page.evaluate(record => window.renderExportDetail(record), base);
      const badge = page.locator('.result-badge');
      assert.match(await badge.innerText(), /Export comparison only.*source not verified/);
      assert.match(await page.locator('.sharepoint-panel').innerText(), /not individual SharePoint record verification/);
      assert.equal(await page.getByText(/12 SharePoint records were excluded/).count(), 1);
      await page.evaluate(record => window.renderExportDetail({
        ...record, sharepoint: { status: 'differences', matched_rows: 7, report_rows: 8, undated: { count: 1 } },
      }), base);
      assert.match(await badge.innerText(), /comparison found differences/);
      assert.equal(await page.getByText(/1 SharePoint record was excluded/).count(), 1);
      await page.evaluate(record => window.renderExportDetail({
        ...record, sharepoint: { status: 'match', matched_rows: 8 },
      }), base);
      assert.equal(await page.getByText(/excluded because the work date is missing/).count(), 0);
      assert.deepEqual(errors, []);
      await context.close();
      console.log(`Verified export coverage wording at ${width}px`);
    }
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err); process.exitCode = 1; });
