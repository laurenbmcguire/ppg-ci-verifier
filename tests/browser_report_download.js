// Desktop and mobile download-event tests with synthetic bytes and no providers.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const http = require('node:http');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');

async function main() {
  const source = await fs.readFile('web/app.js', 'utf8');
  const between = (a, b) => {
    const start = source.indexOf(a), end = source.indexOf(b, start);
    assert.ok(start >= 0 && end > start);
    return source.slice(start, end);
  };
  const script = between('  const $ =', '  async function api(') +
    between('  function reportDownloadHref(', '  // Download the saved copy,') +
    between('  function fdPreview(c)', '  async function fdApprove(') +
    between('  function downloadWithChanges(', '  function updateDownloads(') + `
    const state = {busy:false};
    const revisionOf = r => r.revision || 1;
    const toast = (text, error) => { $('status').textContent = text; };
    const plural = (n, noun) => n + ' ' + noun + (n === 1 ? '' : 's');
    const icon = () => null, showWs = s => s, fdRemovePreview = () => {};
    const report = {filename:'Synthetic.xlsx',file_hash:'a'.repeat(64)};
    const newer = {filename:'Synthetic fixed.xlsx',file_hash:'b'.repeat(64)};
    const optsSeen = [];
    const applyFixes = async (_accepted, _dec, _edits, opts) => {
      optsSeen.push(opts.download);
      if (opts.download) await saveReportDownload(newer);
      opts.beforeOpen();
      return newer.file_hash;
    };
    const capture = {report,total:1,binding:{file_hash:report.file_hash},
      accepted:[],dec:{},edits:{manual:{sheet:'Synthetic',cell:'A1',before:'1',after:'2'}}};
    $('controls').append(savedDownloadLink(report,{id:'saved'},'Download saved report'),
      h('button',{id:'with-changes',onclick:()=>downloadWithChanges(capture)},'Download with changes'),
      h('button',{id:'review-only',onclick:()=>fdPreview(capture)},'Preview checks only'));
    window.optsSeen=optsSeen;
  `;
  const saved = Buffer.from('synthetic-saved-report-bytes');
  const fixed = Buffer.from('synthetic-corrected-report-bytes');
  const requests = [];
  let returnHtml = false;
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://localhost');
    if (url.pathname === '/') {
      res.setHeader('Content-Type', 'text/html');
      return res.end('<meta name=viewport content="width=device-width,initial-scale=1"><main id=controls></main><p id=status></p><script src=/fixture.js></script>');
    }
    if (url.pathname === '/fixture.js') {
      res.setHeader('Content-Type','text/javascript');
      return res.end(script);
    }
    if (url.pathname !== '/api/spreadsheets/download') return res.writeHead(404).end();
    const id = url.searchParams.get('id');
    assert.equal(url.searchParams.get('as'), 'stored');
    requests.push(id);
    if (returnHtml) return res.writeHead(200, {'Content-Type':'text/html'}).end('<h1>Sign in</h1>');
    const corrected = id === 'b'.repeat(64);
    res.writeHead(200, {'Content-Type':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      'Content-Disposition':`attachment; filename="${corrected ? 'Synthetic fixed' : 'Synthetic'}.xlsx"`});
    res.end(corrected ? fixed : saved);
  });
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  const base='http://127.0.0.1:'+server.address().port;
  let browser;
  try {
    browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE,args:['--no-sandbox']});
    for (const width of [1200,390]) {
      const ctx=await browser.newContext({viewport:{width,height:800},acceptDownloads:true});
      await ctx.route('**/*', r=>r.request().url().startsWith(base+'/') ? r.continue() : r.abort());
      const page=await ctx.newPage(), errors=[];
      page.on('pageerror', e=>errors.push(String(e)));
      await page.goto(base);
      const start=requests.length;
      const [first] = await Promise.all([page.waitForEvent('download'),page.locator('#saved').click()]);
      assert.equal(first.suggestedFilename(),'Synthetic.xlsx');
      assert.deepEqual(await fs.readFile(await first.path()),saved);
      assert.equal(requests.at(-1),'a'.repeat(64));
      assert.equal(page.url(),base+'/');
      await page.locator('#with-changes').click();
      await page.locator('#fd-preview-dialog').waitFor();
      assert.equal(requests.length,start+1);
      assert.deepEqual(await page.evaluate(()=>optsSeen),[]);
      const [next] = await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Apply 1 change and download',exact:true}).click()]);
      assert.equal(next.suggestedFilename(),'Synthetic fixed.xlsx');
      assert.deepEqual(await fs.readFile(await next.path()),fixed);
      assert.equal(requests.at(-1),'b'.repeat(64));
      await page.locator('#review-only').click();
      await page.getByRole('button',{name:'Apply 1 change and re-check',exact:true}).click();
      assert.deepEqual(await page.evaluate(()=>optsSeen),[true,false]);
      assert.equal(requests.length,start+2);
      returnHtml=true;
      const noFile=page.waitForEvent('download',{timeout:600}).then(()=>false,()=>true);
      await page.locator('#saved').click();
      await page.getByText('The server did not return the report file. No file was saved.',{exact:true}).waitFor();
      assert.equal(await noFile,true);
      returnHtml=false;
      assert.deepEqual(errors,[]);
      await ctx.close();
      console.log(`PASS direct saved file, reviewed corrected file, and HTML refusal at ${width}px`);
    }
  } finally {
    await browser?.close();
    await new Promise(resolve=>server.close(resolve));
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
