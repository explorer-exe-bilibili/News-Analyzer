// Build Douyin comment CSVs from the raw public comment API responses.
// Only writes into this directory. Raw files contain API user objects; they are NOT part of deliverables.
const fs = require('fs');
const path = require('path');
const ROOT = __dirname;
const RAW = path.join(ROOT, 'raw');
const EVENTS = [
  { eventId:'e-20261215-153', slug:'fazhan_chengguo', title:'让发展成果更多更公平惠及各国人民', hotRank:1, sentenceId:'2808787', videoId:'7718741561210654002', author:'中国日报网', publish:'2026-12-13 18:59', videoTitle:'【让发展成果更多更公平惠及各国人民】“无论国际形势如何变化，中国始终心系全球南方、扎根全球南方。”……（中国日报第一频道出品）', totalNote:'接口 total=78', method:'bsk（BrowserSkill，Edge Agent Window）+ debug 响应抓取', collectedAt:'2026-12-15 23:30–23:39（Asia/Shanghai）' },
  { eventId:'e-20261215-154', slug:'huigu2026', title:'一条视频带你回顾2026', hotRank:2, sentenceId:'2805976', videoId:'7719287525575036175', author:'JesseNewman', publish:'2026-12-15 12:00', videoTitle:'2026网络热梗盘点，把今年全网最上头的“梗”，焊进这一分钟 #抖音精选影娱年终大赏 #抖音热点记忆2026 #2026网络热梗 #年度热梗盘点提前安排上了', totalNote:'采集时接口 total=165（重新加载后为 166，评论数实时变化）', method:'bsk（BrowserSkill，Edge Agent Window）+ debug 响应抓取', collectedAt:'2026-12-15 23:27–23:46（Asia/Shanghai）' },
  { eventId:'e-20261215-155', slug:'chihao_wanhao', title:'我的年度总结是吃好玩好', hotRank:3, sentenceId:'2808252', videoId:'7716487638392104403', author:'行缘大姑婆👵', publish:'（API create_time=1796634784）', videoTitle:'一整年不上班纯环游世界！一个月要花多少？ 😡 本视频耗时365天，21国60城！谢谢大家一整年的支持😭我们明年继续！#2026旅途故事大赏 #2026我的旅途之最 #交换世界计划 #交换100个旅途故事 #真实生活分享计划', totalNote:'接口 total=7191', method:'隔离 headless Edge + CDP，读取页面自身请求的公开 comment/list 响应（改用 bsk 之前完成）', collectedAt:'2026-12-15 23:22–23:24（Asia/Shanghai）' },
  { eventId:'e-20261215-156', slug:'g20_jingmao', title:'G20经贸合作应因时而生与时俱进', hotRank:4, sentenceId:'2808791', videoId:'7719209501722692902', author:'中国日报', publish:'2026-12-15 01:15', videoTitle:'#媒体原创#商务部与联合国贸发会议联合发布2份报告 商务部国际经贸关系司司长：#G20经贸合作应因时而生与时俱进 当地时间12月14日……（记者 葛歆睿 李娜 视频 夏梦晨）', totalNote:'接口 total=52→54（实时变化）', method:'隔离 headless Edge + CDP，读取页面自身请求的公开 comment/list 响应（改用 bsk 之前完成）', collectedAt:'2026-12-15 23:16–23:20（Asia/Shanghai）' },
];
function csvField(v){ const s=v==null?'':String(v); const needs=/[",\r\n]/.test(s)||/^[=+\-@]/.test(s); return needs?'"'+s.replace(/"/g,'""')+'"':s; }
function toCsv(rows){ const lines=['user,platform,time,text,likes']; for(const r of rows) lines.push([r.user,r.platform,r.time,r.text,r.likes].map(csvField).join(',')); return lines.join('\r\n')+'\r\n'; }
function fmtTime(ts){ const d=new Date((Number(ts)+8*3600)*1000); const p=n=>String(n).padStart(2,'0'); return d.getUTCFullYear()+'-'+p(d.getUTCMonth()+1)+'-'+p(d.getUTCDate())+' '+p(d.getUTCHours())+':'+p(d.getUTCMinutes()); }
function cleanText(s){ return String(s==null?'':s).replace(/\r\n/g,'\n').replace(/\r/g,'\n').trim(); }
function cleanUser(s){ return String(s==null?'':s).replace(/[\r\n\t]+/g,' ').trim(); }
const report=[];
for(const ev of EVENTS){
  const dir=path.join(RAW, ev.eventId);
  const pages=[];
  for(const f of fs.readdirSync(dir).filter(x=>x.startsWith('comment')&&x.endsWith('.json')).sort()){
    const j=JSON.parse(fs.readFileSync(path.join(dir,f),'utf8'));
    if(!/\/comment\/list\//.test(j.url||'')) continue;
    const b=typeof j.body==='string'?JSON.parse(j.body):j.body;
    const comments=Array.isArray(b.comments)?b.comments:[];
    const m=(j.url.match(/[?&]cursor=(\d+)/)||[])[1]; const m2=(j.url.match(/[?&]count=(\d+)/)||[])[1];
    const start=m!=null?Number(m):(Number(b.cursor||0)-comments.length);
    pages.push({file:f,start,n:comments.length,next:b.cursor,total:b.total,has_more:b.has_more,comments,savedAt:j.collectedAt||null});
  }
  pages.sort((a,b)=>a.start-b.start);
  const seen=new Set(); const rows=[]; const dup=[];
  for(const page of pages){ for(const c of page.comments){ const cid=String(c.cid||''); if(!cid||seen.has(cid)){ if(cid) dup.push(cid); continue; } seen.add(cid); const text=cleanText(c.text); if(!text) continue; rows.push({ user:cleanUser(c.user&&c.user.nickname), platform:'抖音', time:fmtTime(c.create_time), text, likes:Number.isFinite(Number(c.digg_count))?Math.trunc(Number(c.digg_count)):0, cid }); } }
  const csv=toCsv(rows); const outName='douyin_'+ev.eventId+'_'+ev.slug+'.csv'; const outPath=path.join(ROOT,outName); fs.writeFileSync(outPath,csv,'utf8');
  const quoted=rows.filter(r=>/[,"\r\n]/.test(r.text)||/^[=+\-@]/.test(r.text)||/^[=+\-@]/.test(r.user)).length;
  report.push({eventId:ev.eventId,outName,rows:rows.length,pages:pages.map(p=>({file:p.file,start:p.start,n:p.n,next:p.next,total:p.total,savedAt:p.savedAt})),dups:dup.length,quotedFields:quoted,first:rows.slice(0,2),last:rows.slice(-1)[0],userStartsAt:rows.filter(r=>/^@/.test(r.user)).length,textStartsSpecial:rows.filter(r=>/^[=+\-@]/.test(r.text)).length,emptyUsers:rows.filter(r=>!r.user).length});
}
fs.writeFileSync(path.join(ROOT,'build_report.json'),JSON.stringify(report,null,2));
for(const r of report){ console.log('==',r.eventId,'->',r.outName,'rows',r.rows,'pages',JSON.stringify(r.pages),'dups',r.dups,'quoted',r.quotedFields,'emptyUsers',r.emptyUsers); console.log('  first:',JSON.stringify(r.first[0])); console.log('  second:',JSON.stringify(r.first[1])); }