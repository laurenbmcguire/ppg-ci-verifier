const test=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('web/app.js','utf8'), h=(tag,attrs,...children)=>({tag,attrs,children:children.flat(Infinity).filter(Boolean),append(...kids){this.children.push(...kids.flat(Infinity).filter(Boolean));}});
const ctx=vm.createContext({h,state:{}});vm.runInContext(source.slice(source.indexOf('  function fdCheckCatalog('),source.indexOf('  function drawSideTabs(')),ctx);
test('shows catalog beside workbook, groups are read-only and unavailable status is not a pass',()=>{
 const node=ctx.fdCheckCatalog({check_catalog:[{title:'Against SharePoint',status:'Not verified',evidence:'No exact source',items:['record membership','native date']}]});
 const s=JSON.stringify(node);assert.match(s,/What the verifier checks/);assert.match(s,/Not verified/);assert.match(s,/native date/);assert.match(s,/not a pass/);
 assert.equal(node.attrs.open,true);assert.doesNotMatch(s,/"onclick"/);
 assert.match(source,/fdReportSummary\(r\), fdCheckCatalog\(r\), fdComparison\(r\)/);
 assert.match(source,/fdCheckCatalog\(r\), h\('div', \{class: 'sidebody'\}/);
});
test('old responses truthfully show catalog unavailable',()=>{assert.match(JSON.stringify(ctx.fdCheckCatalog({})),/not returned/);});
