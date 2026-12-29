const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const src=fs.readFileSync('web/app.js','utf8'),between=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)));
const stale='outdated_checks_require_recheck';
function harness({draft=false,fields=false,blocked=false,readonly=false,navigate=false,fail=false}={}){
 const report={file_hash:'r',check_hash:'old',internal_check_status:stale}, state={report,selected:'r',fixes:[],aiOn:true};
 if(blocked)state.busy=true;if(readonly)report.approval=true;
 const calls=[],toasts=[],dialog={close:()=>calls.push('close')};
 const ctx=vm.createContext({state,document:{querySelectorAll:q=>q.startsWith('dialog.')?[dialog]:fields?[{value:'draft',defaultValue:''}]:[]},
  store:{get:()=>draft?{cell:{}}:{}},editsKey:()=> 'draft',toast:m=>toasts.push(m),fdRecheck:async()=>{calls.push('recheck');if(fail)return false;state.report={file_hash:navigate?'other':'r',check_hash:'fresh',internal_check_status:'findings'};return true;},
  fdItems:()=>{throw Error('Never reuse stale selections')},fdAIFixRun:()=>{throw Error('Never call or save AI on stale selection')}});
 vm.runInContext(between('  function versionReadOnly(', '  function versionLinks(')+between('  async function fdRecheckBeforeAI(', '  // What Dex had left as written')+between('  async function fdAIFixNow(', '  // Cells (or whole rows)'),ctx);
 return {ctx,state,calls,toasts,run:()=>ctx.fdAIStart(null,{everything:true}),group:()=>ctx.fdAIFixNow([{key:'old',fp:'old-fp'}])};
}
for(const route of ['run','group'])test(route+' refreshes old report, never submits old scope',async()=>{const h=harness();await h[route]();assert.deepEqual(h.calls,['close','recheck']);assert.match(h.toasts.at(-1),/Review the current findings/);assert.equal(h.state.report.check_hash,'fresh')});
for(const opt of ['draft','fields','blocked','readonly'])test(opt+' preserves current report and does not initiate recheck',async()=>{const h=harness({[opt]:true});await h.run();assert.deepEqual(h.calls,[]);assert.equal(h.state.report.check_hash,'old')});
for(const opt of ['navigate','fail'])test(opt+' does not claim refreshed or trigger another action',async()=>{const h=harness({[opt]:true});await h.run();assert.deepEqual(h.calls,['close','recheck']);assert.ok(!h.toasts.some(t=>t.includes('Checks refreshed.')))});
test('stale check is explicitly categorized, no provider claim',()=>{const ctx=vm.createContext({});vm.runInContext(between('  function fdAIRequestFailure(', '  // Own the read-only proposal'),ctx);let f=ctx.fdAIRequestFailure({httpStatus:409,message:'Re-check this report before preparing suggestions.'});assert.equal(f.category,'recheck');assert.match(f.reason,/older rules/);assert.doesNotMatch(f.reason,/provider/);});
test('direct proposal refuses outdated report before locking or sending',async()=>{let failure;const report={file_hash:'r',check_hash:'old',internal_check_status:stale},binding={file_hash:'r',expected_check_hash:'old'},state={report,selected:'r',aiOn:true};const ctx=vm.createContext({state,reviewBinding:()=>binding,document:{querySelectorAll:()=>[]},api:()=>{throw Error('No request permitted')}});vm.runInContext(between('  async function fdPrepareAI(', '  // AI provides a read-only explanation'),ctx);await ctx.fdPrepareAI([{key:'old',fp:'fp',state:'open'}],binding,{failure:e=>failure=e});assert.equal(failure.aiCategory,'recheck');assert.equal(failure.httpStatus,409)});
