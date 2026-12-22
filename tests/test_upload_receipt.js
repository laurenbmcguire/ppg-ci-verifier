// Exercise actual upload functions with a synthetic file and controlled transport/DOM.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const code = fs.readFileSync('web/app.js', 'utf8');
const section = (a,b) => code.slice(code.indexOf(a), code.indexOf(b,code.indexOf(a)));
const uploadCode = section('  async function upload(files)', '  // Explicit preview of one captured correction batch.') +
  section('  function renderUploadReceipt(', "  $('file-input').addEventListener('change'") +
  '\nthis.runUpload = upload; this.one = uploadOne;';
const hash = 'a'.repeat(64), item = {filename:'Synthetic.xlsx',file_hash:hash};
function fixture(mode) {
  const calls=[], picks=[], results=[], rows=[], toasts=[];
  function h(tag, attrs, ...nodes) {
    return {tag,attrs,nodes,style:{},textContent:nodes.filter(n=>typeof n==='string').join(' '), classList:{add(){}},append(...more){this.nodes.push(...more)},replaceChildren(...more){if(mode==='render-error'&&tag==='div')throw Error('display error');this.nodes=more;}};
  }
  const ctx = {h, $:()=>({prepend:r=>rows.push(r)}), CHUNK:10, crypto:{randomUUID:()=> 'test-id'},
    sha256:async()=>hash, toBase64:async()=> 'Zml4dHVyZQ==', toast:(...a)=>toasts.push(a),
    select:(...args)=>picks.push(args), showResult:(...args)=>results.push(args),
    loadList:async()=>{if(mode==='refresh-error')throw Error('read failed')},
    api:async (path,body)=>{calls.push([path,body]); if(path.endsWith('/part')){if(mode==='part-error')throw Error('part failed');return {};}
      if(path.endsWith('/finish')){if(['ambiguous','unknown','wrong-recovery'].includes(mode))throw Error('timeout');return {item:mode==='idempotent'?{...item,idempotent:true}:item};}
      if(mode==='unknown')throw Error('read failed');
      if(mode==='wrong-recovery')return {...item,file_hash:'b'.repeat(64)};
      return item;
    }
  };
  vm.runInNewContext(uploadCode,ctx);
  const file={name:item.filename,size:7,slice:()=>new Uint8Array([42])};
  const flatten=n=>[n.textContent,...n.nodes.filter(x=>x&&typeof x==='object').flatMap(flatten)].join(' ');
  return {ctx,file,calls,picks,results,rows,toasts,flatten};
}
(async()=>{
 for(const mode of ['success','idempotent','ambiguous','render-error','refresh-error','unknown','wrong-recovery','part-error']){
    const f=fixture(mode); await f.ctx.runUpload([f.file]);
    const finish=f.calls.filter(c=>c[0].endsWith('/finish')).length;
    const text=f.flatten(f.rows[0]);
    if(['unknown','wrong-recovery','part-error'].includes(mode)){
      assert.equal(f.picks.length,0);assert.match(text,mode==='part-error'?/did not reach the save step/:/save outcome could not be confirmed/);
    } else {
      assert.equal(f.picks.length,1);assert.equal(f.picks[0][0],hash);assert.equal(f.picks[0][1],true);
      assert.equal(f.results.length,1);assert.match(text,/saved/i);assert.doesNotMatch(text,/nothing was saved/i);
    }
    assert.equal(finish,mode==='part-error'?0:1);
    if(['ambiguous','unknown','wrong-recovery'].includes(mode))assert.equal(f.calls.filter(c=>c[0]==='/api/spreadsheet?id='+hash).length,1);
 }
 console.log('8 upload receipt cases passed');
})().catch(e=>{console.error(e);process.exitCode=1});
