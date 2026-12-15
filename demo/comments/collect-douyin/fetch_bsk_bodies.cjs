const fs=require('fs'); const path=require('path'); const {spawnSync}=require('child_process');
function bsk(args){ const r=spawnSync('bsk',args,{encoding:'utf8',env:{...process.env,BSK_AUTO_START:'0'},maxBuffer:1024*1024*32,windowsHide:true}); if(r.error) throw r.error; let out=r.stdout||''; try{return JSON.parse(out);}catch(e){ throw new Error('bsk non-json: '+out.slice(0,300)+' err:'+(r.stderr||'').slice(0,300)); } }
const runId=process.argv[2]; const outDir=process.argv[3]; const ids=process.argv[4].split(','); const scope=process.argv[5]||'collect-douyin';
fs.mkdirSync(outDir,{recursive:true});
for(const id of ids){
  const meta=bsk(['debug','request',id,'--scope',scope,'--part','metadata','--json']);
  const url=meta.request.url||''; if(!url.includes('/comment/list/') && !url.includes('/aweme/detail/')) { console.log('SKIP',id,url.slice(0,120)); continue; }
  const chars=meta.request.response_body.chars; let text=''; let offset=0; let guard=0;
  while(offset<chars && guard<30){ guard++; const j=bsk(['debug','request',id,'--scope',scope,'--part','response','--offset',String(offset),'--max-chars','16384','--json']); const rb=j.request.response_body; if(!rb||rb.state!=='available') throw new Error('body unavailable '+id+' '+JSON.stringify(rb)); text+=rb.text||''; if(rb.next_offset==null || rb.next_offset<=offset || rb.text==='') break; offset=rb.next_offset; if(text.length>=chars) break; }
  const kind=url.includes('/comment/list/')?'comment':(url.includes('/aweme/detail/')?'detail':'other');
  const file=kind+'_bsk_'+id.replace(/[:]/g,'_')+'.json';
  let parsed=null,perr=null; try{parsed=JSON.parse(text);}catch(e){perr=e.message;}
  fs.writeFileSync(path.join(outDir,file),JSON.stringify({id,url,status:meta.request.status,sequence:meta.request.sequence,chars,got:text.length,parseOk:!!parsed,parseError:perr,collectedAt:new Date().toISOString(),body:parsed||text}));
  console.log(id,kind,meta.request.status,'chars',chars,'got',text.length,'parseOk',!!parsed,'|',url.replace(/^.*comment\/list\/|^.*aweme\/detail\//,'$&').slice(0,0)+'','cursor',parsed&&parsed.cursor,'n',parsed&&(parsed.comments?parsed.comments.length:0),'total',parsed&&parsed.total,'|',file);
}