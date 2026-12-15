// Merge previously collected CSV rows with newly captured logged-in public comment pages (dedupe by cid for new rows;
// old rows carry no cid, so they are matched to new rows by user+time+text, then any unmatched old rows are kept).
const fs = require('fs');
const path = require('path');
const ROOT = __dirname;
const RAW = path.join(ROOT, '_work', 'raw');
const EVENTS = [
  { eventId:'e-20261215-153', csv:'douyin_e-20261215-153_fazhan_chengguo.csv' },
  { eventId:'e-20261215-154', csv:'douyin_e-20261215-154_huigu2026.csv' },
  { eventId:'e-20261215-155', csv:'douyin_e-20261215-155_chihao_wanhao.csv', maxReqCursor:185 },
  { eventId:'e-20261215-156', csv:'douyin_e-20261215-156_g20_jingmao.csv' },
];
function parseCsv(s){ const rows=[]; let row=[],cell='',q=false; for(let i=0;i<s.length;i++){ const c=s[i]; if(q){ if(c==='\"'){ if(s[i+1]==='\"'){ cell+='\"'; i++; } else q=false; } else cell+=c; } else { if(c==='\"') q=true; else if(c===','){ row.push(cell); cell=''; } else if(c==='\n'){ row.push(cell); rows.push(row); row=[]; cell=''; } else if(c==='\r'){} else cell+=c; } } if(cell!==''||row.length){ row.push(cell); rows.push(row); } return rows; }
function csvField(v){ const s=v==null?'':String(v); const needs=/[\",\r\n]/.test(s)||/^[=+\-@]/.test(s); return needs?'\"'+s.replace(/\"/g,'\"\"')+'\"':s; }
function toCsv(rows){ const lines=['user,platform,time,text,likes']; for(const r of rows) lines.push([r.user,r.platform,r.time,r.text,r.likes].map(csvField).join(',')); return lines.join('\r\n')+'\r\n'; }
function fmtTime(ts){ const d=new Date((Number(ts)+8*3600)*1000); const p=n=>String(n).padStart(2,'0'); return d.getUTCFullYear()+'-'+p(d.getUTCMonth()+1)+'-'+p(d.getUTCDate())+' '+p(d.getUTCHours())+':'+p(d.getUTCMinutes()); }
function cleanText(s){ return String(s==null?'':s).replace(/\r\n/g,'\n').replace(/\r/g,'\n').trim(); }
function cleanUser(s){ return String(s==null?'':s).replace(/[\r\n\t]+/g,' ').trim(); }
const SEP='\u0001';
const filter=process.argv[2]||null; const report=[];
for(const ev of EVENTS){
  if(filter && filter!==ev.eventId) continue;
  const dir=path.join(RAW,ev.eventId); const csvPath=path.join(ROOT,ev.csv);
  const oldParsed=parseCsv(fs.readFileSync(csvPath,'utf8'));
  const oldRows=oldParsed.slice(1).filter(r=>r.length>=5&&r[3]).map(r=>({user:r[0],platform:r[1],time:r[2],text:r[3],likes:Number(r[4])||0}));
  const pages=[];
  if(fs.existsSync(dir)){ for(const f of fs.readdirSync(dir).filter(x=>/^comment.*\.json$/.test(x)).sort()){ let j; try{ j=JSON.parse(fs.readFileSync(path.join(dir,f),'utf8')); }catch(e){ continue; } if(!/\/comment\/list\//.test(j.url||'')) continue; let b; try{ b=typeof j.body==='string'?JSON.parse(j.body):j.body; }catch(e){ continue; } if(!b||!Array.isArray(b.comments)) continue; const m=(j.url.match(/[?&]cursor=(\d+)/)||[])[1]; pages.push({file:f,reqCursor:m==null?NaN:Number(m),n:b.comments.length,next:b.cursor,total:b.total,comments:b.comments,collectedAt:j.collectedAt||null}); } }
  pages.sort((a,b)=>{ const d=(isNaN(a.reqCursor)?1e9:a.reqCursor)-(isNaN(b.reqCursor)?1e9:b.reqCursor); return d||a.file.localeCompare(b.file); });
  const selectedPages = pages.filter(pg => ev.maxReqCursor==null || (Number.isFinite(pg.reqCursor) && pg.reqCursor <= ev.maxReqCursor));
  const seenCid=new Set(); const newRows=[]; let dupCid=0;
  for(const pg of selectedPages){ for(const c of pg.comments){ const cid=String(c.cid||''); if(!cid||seenCid.has(cid)){ dupCid++; continue; } seenCid.add(cid); const text=cleanText(c.text); if(!text) continue; const user=cleanUser(c.user&&c.user.nickname); const time=fmtTime(c.create_time); const likes=Number.isFinite(Number(c.digg_count))?Math.trunc(Number(c.digg_count)):0; newRows.push({user,platform:'抖音',time,text,likes,cid,key:user+SEP+time+SEP+text}); } }
  const newKeyCount=new Map(); for(const r of newRows){ newKeyCount.set(r.key,(newKeyCount.get(r.key)||0)+1); }
  const oldRemaining=[]; let matchedOld=0;
  for(const o of oldRows){ const key=o.user+SEP+o.time+SEP+o.text; const cnt=newKeyCount.get(key)||0; if(cnt>0){ newKeyCount.set(key,cnt-1); matchedOld++; } else oldRemaining.push(o); }
  const finalRows=[...newRows,...oldRemaining].map(r=>({user:r.user,platform:'抖音',time:r.time,text:r.text,likes:r.likes}));
  fs.writeFileSync(csvPath,toCsv(finalRows),'utf8');
  const times=finalRows.map(r=>r.time).sort(); const rep={eventId:ev.eventId,csv:ev.csv,oldRows:oldRows.length,pages:selectedPages.map(p=>({file:p.file,reqCursor:p.reqCursor,n:p.n,next:p.next,total:p.total,collectedAt:p.collectedAt})),newUnique:newRows.length,dupCidInNew:dupCid,matchedOld,oldRemaining:oldRemaining.length,finalRows:finalRows.length,maxLikes:Math.max(...finalRows.map(r=>r.likes)),minTime:times[0],maxTime:times[times.length-1]};
  report.push(rep);
  console.log('==',ev.eventId,'old',rep.oldRows,'newUnique',rep.newUnique,'matchedOld',rep.matchedOld,'oldRemaining',rep.oldRemaining,'FINAL',rep.finalRows,'dupCidInNew',rep.dupCidInNew,'pages',selectedPages.length,'maxLikes',rep.maxLikes,'time',rep.minTime,'..',rep.maxTime);
  console.log('   pageCursors',selectedPages.map(p=>p.reqCursor+':'+p.n+'->'+p.next).join(', '));
}
fs.writeFileSync(path.join(ROOT,'_work','merge_report_'+(filter||'all')+'.json'),JSON.stringify(report,null,2));