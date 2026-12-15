// Fetch every GET comment/list response body captured in a bsk debug run (one per cursor), using the bsk CLI.
// Usage: node fetch_comment_pages.cjs <runId> <outDir> [scope]
const fs=require('fs'); const path=require('path'); const {spawnSync}=require('child_process');
const scope=process.argv[4]||'collect-douyin';
function bsk(args){ const r=spawnSync('bsk',args,{encoding:'utf8',env:{...process.env,BSK_AUTO_START:'0'},maxBuffer:1024*1024*64,windowsHide:true}); if(r.error) throw r.error; const out=r.stdout||''; try{ return JSON.parse(out); }catch(e){ throw new Error('bsk non-json: '+out.slice(0,300)+' err:'+(r.stderr||'').slice(0,200)); } }
const runId=process.argv[2]; const outDir=process.argv[3]; if(!runId||!outDir){ console.error('usage: runId outDir [scope]'); process.exit(1); }
fs.mkdirSync(outDir,{recursive:true});
const list=bsk(['debug','requests','--scope',scope,'--run-id',runId,'--url','comment/list','--limit','100','--budget','262144','--json']);
const reqs=list.requests||[]; console.log('comment/list requests in listing:',reqs.length,'truncated:',!!list.truncated);
const groups=new Map(); for(const r of reqs){ const u=r.url||''; const m=u.match(/[?&]cursor=(\d+)/); const c=u.match(/[?&]count=(\d+)/); const k=(m?m[1]:'x')+'|'+(c?c[1]:'x'); if(!groups.has(k)) groups.set(k,[]); groups.get(k).push(r); }
const keys=[...groups.keys()].sort((a,b)=>Number(a.split('|')[0])-Number(b.split('|')[0]));
for(const key of keys){
  const [cursor,count]=key.split('|');
  const existing=fs.readdirSync(outDir).find(f=>f.startsWith('comment_cursor'+cursor+'_count'+count+'_'));
  if(existing){ let ok=false; try{ ok=!!JSON.parse(fs.readFileSync(path.join(outDir,existing),'utf8')).parseOk; }catch(e){} if(ok){ console.log('skip existing cursor',cursor,'count',count,'|',existing); continue; } }
  let chosen=null;
  for(const r of groups.get(key)){ let meta; try{ meta=bsk(['debug','request',r.id,'--scope',scope,'--part','metadata','--json']); }catch(e){ continue; } const q=meta.request||{}; const rb=q.response_body||{}; if(q.method==='GET' && rb.state==='available' && rb.chars>0){ chosen={r,meta}; break; } }
  if(!chosen){ console.log('NO GET BODY for cursor',cursor,'count',count,'candidates',groups.get(key).map(r=>r.id).join(',')); continue; }
  const q=chosen.meta.request; const chars=q.response_body.chars; let text=''; let offset=0; let guard=0;
  while(offset<chars && guard<40){ guard++; const j=bsk(['debug','request',chosen.r.id,'--scope',scope,'--part','response','--offset',String(offset),'--max-chars','16384','--json']); const rb=j.request.response_body; if(!rb||rb.state!=='available') throw new Error('body unavailable '+chosen.r.id+' '+JSON.stringify(rb)); text+=rb.text||''; if(rb.next_offset==null || rb.next_offset<=offset || rb.text==='') break; offset=rb.next_offset; if(text.length>=chars) break; }
  let parsed=null,perr=null; try{ parsed=JSON.parse(text); }catch(e){ perr=e.message; }
  const file='comment_cursor'+cursor+'_count'+count+'_'+chosen.r.id.replace(/[:]/g,'_')+'.json';
  fs.writeFileSync(path.join(outDir,file),JSON.stringify({id:chosen.r.id,url:q.url,status:q.status,chars,got:text.length,parseOk:!!parsed,collectedAt:new Date().toISOString(),body:parsed||text}));
  console.log('cursor',cursor,'count',count,'status',q.status,'chars',chars,'got',text.length,'parseOk',!!parsed,'n',parsed&&parsed.comments?parsed.comments.length:null,'total',parsed&&parsed.total,'next',parsed&&parsed.cursor,'|',file);
}