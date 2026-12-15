// Collect public comments from a Douyin hot-topic detail page in an isolated headless Edge.
// No login, no captcha solving, no signature forging: only observes what the public page loads.
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const sleep = ms => new Promise(r=>setTimeout(r,ms));
async function main(){
  const eventId = process.argv[2];
  const sentenceId = process.argv[3];
  const maxScrolls = parseInt(process.argv[4] || '10', 10);
  const outDir = path.resolve(__dirname, 'raw', eventId);
  fs.mkdirSync(outDir, {recursive:true});
  for(const f of fs.readdirSync(outDir)) fs.unlinkSync(path.join(outDir,f));
  const port = 9300 + Math.floor(Math.random()*300);
  const profile = path.resolve(__dirname, 'tmp-collect-' + eventId);
  try{ fs.rmSync(profile,{recursive:true,force:true}); }catch(e){}
  fs.mkdirSync(profile,{recursive:true});
  const child = spawn(EDGE, ['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-extensions','--window-size=1440,1100','--lang=zh-CN','--remote-debugging-port='+port,'--user-data-dir='+profile,'about:blank'], {stdio:'ignore'});
  let version=null; for(let i=0;i<40;i++){ try{ const r=await fetch('http://127.0.0.1:'+port+'/json/version'); if(r.ok){ version=await r.json(); break; } }catch(e){} await sleep(500); }
  if(!version) throw new Error('DevTools endpoint not ready');
  const targets=await (await fetch('http://127.0.0.1:'+port+'/json')).json();
  const page=targets.find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl); await new Promise((res,rej)=>{ ws.onopen=res; ws.onerror=rej; });
  let seq=0; const pending=new Map(); const network=[]; const interesting=new Map(); let fileSeq=0;
  const commentPages=[]; const detailPages=[]; const saved=[];
  const saveBody=(meta,body,txt)=>{ const fn=meta.kind+'_'+String(fileSeq++).padStart(3,'0')+'.json'; fs.writeFileSync(path.join(outDir,fn), JSON.stringify({url:meta.url,status:meta.status,collectedAt:new Date().toISOString(),body:txt})); const entry={file:fn,url:meta.url,status:meta.status,kind:meta.kind,length:txt.length}; saved.push(entry); let d=null; try{ d=JSON.parse(txt); }catch(e){} if(meta.kind==='comment'&&d){ commentPages.push({file:fn,status:d.status_code,n:(d.comments||[]).length,total:d.total,cursor:d.cursor,has_more:d.has_more,aweme_id:(meta.url.match(/aweme_id=(\d+)/)||[])[1]}); } else if(meta.kind==='detail'&&d){ detailPages.push({file:fn,status:d.status_code,aweme_id:(d.aweme_detail&&d.aweme_detail.aweme_id)||null,desc:d.aweme_detail&&d.aweme_detail.desc,author:d.aweme_detail&&d.aweme_detail.author&&d.aweme_detail.author.nickname}); } };
  ws.onmessage=ev=>{ const msg=JSON.parse(ev.data); if(msg.id){ const p=pending.get(msg.id); if(p){ pending.delete(msg.id); msg.error?p.rej(new Error(JSON.stringify(msg.error))):p.res(msg.result); } return; }
    if(msg.method==='Network.responseReceived'){ const r=msg.params.response; const t=msg.params.type; if(['XHR','Fetch','Document'].includes(t)) network.push({type:t,status:r.status,mime:r.mimeType,url:r.url});
      if(t==='XHR'||t==='Fetch'){ const u=r.url; if(/aweme\/v1\/web\/comment\/list/.test(u)) interesting.set(msg.params.requestId,{kind:'comment',url:u,status:r.status}); else if(/aweme\/v1\/web\/aweme\/detail/.test(u)) interesting.set(msg.params.requestId,{kind:'detail',url:u,status:r.status}); } }
    if(msg.method==='Network.loadingFinished' && interesting.has(msg.params.requestId)){ const meta=interesting.get(msg.params.requestId); interesting.delete(msg.params.requestId); send('Network.getResponseBody',{requestId:msg.params.requestId}).then(b=>{ const txt=b.base64Encoded?Buffer.from(b.body,'base64').toString('utf8'):b.body; saveBody(meta,b,txt); }).catch(e=>{ saved.push({kind:meta.kind,url:meta.url,error:e.message}); }); }
  };
  const send=(method,params={})=>new Promise((res,rej)=>{ const id=++seq; pending.set(id,{res,rej}); ws.send(JSON.stringify({id,method,params})); });
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  const evalJs=async expr=>{ const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true}); return r.result&&r.result.value; };
  const targetUrl='https://www.douyin.com/hot/'+sentenceId;
  await send('Page.navigate',{url:targetUrl});
  let state=null; const t0=Date.now();
  while(Date.now()-t0<30000){ await sleep(1000); const cur=await evalJs('location.href+"\n"+document.title+"\n"+document.readyState').catch(()=>''); if(cur && /\/video\/|\/note\//.test(cur.split('\n')[0]) && cur.includes('complete')){ state=cur; break; } if(cur && cur.includes('验证码')){ state=cur; break; } }
  await sleep(3000);
  const snap=async label=>{ const data=await evalJs('JSON.stringify({url:location.href,title:document.title,text:(document.body?document.body.innerText:"").slice(0,80000)})'); let p; try{p=JSON.parse(data);}catch(e){p={raw:data};} console.log('--- '+label+' url='+(p.url||'').slice(0,170)+' title='+(p.title||'').slice(0,60)+' textlen='+(p.text||'').length); return p; };
  const afterLoad=await snap('after-load');
  await send('Page.captureScreenshot',{format:'png'}).then(s=>fs.writeFileSync(path.join(outDir,'page_after_load.png'),Buffer.from(s.data,'base64'))).catch(()=>{});
  const scrollJs=`(()=>{let n=0; for(const el of document.querySelectorAll('*')){ const sh=el.scrollHeight, ch=el.clientHeight; if(sh-ch>40 && ch>100){ const before=el.scrollTop; el.scrollTop=before+600; if(el.scrollTop!==before){ n++; try{ el.dispatchEvent(new Event('scroll',{bubbles:true})); }catch(e){} } } } window.scrollBy(0,600); return n; })()`;
  for(let i=0;i<maxScrolls;i++){
    const totalUniqueBefore=saved.length;
    const scrolled=await evalJs(scrollJs).catch(e=>-1);
    await sleep(2600);
    const cs=commentPages; const total=cs.length?cs[cs.length-1].total:0; console.log('scroll',i+1,'elementsScrolled',scrolled,'commentPages',cs.length,'lastTotal',total);
    if(total>0 && cs.length>0){ let maxCursor=0; for(const c of cs) maxCursor=Math.max(maxCursor, c.cursor||0); if(maxCursor>=Math.min(total, 100)) break; }
  }
  await sleep(1500);
  const afterScroll=await snap('after-scroll');
  await send('Page.captureScreenshot',{format:'png'}).then(s=>fs.writeFileSync(path.join(outDir,'page_after_scroll.png'),Buffer.from(s.data,'base64'))).catch(()=>{});
  const meta={eventId,sentenceId,targetUrl,requestedAt:new Date().toISOString(),browser:version.Browser,afterLoad,afterScroll,commentPages,detailPages,saved,network};
  fs.writeFileSync(path.join(outDir,'meta.json'),JSON.stringify(meta,null,2));
  console.log('SUMMARY',JSON.stringify({eventId,sentenceId,url:afterScroll.url,title:(afterScroll.title||'').slice(0,50),commentPages,detailPages}));
  try{ const b=await (await fetch('http://127.0.0.1:'+port+'/json/version')).json(); const bws=new WebSocket(b.webSocketDebuggerUrl); await new Promise(r=>{bws.onopen=r;}); bws.send(JSON.stringify({id:1,method:'Browser.close'})); await sleep(800); }catch(e){}
  try{ child.kill(); }catch(e){} await sleep(300); process.exit(0);
}
main().catch(e=>{ console.error('FATAL',e); process.exit(1); });