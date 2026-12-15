const fs=require('fs'),path=require('path');
const UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';
const queries=['从深圳到迈阿密','深圳 迈阿密','塔克拉玛干沙漠下雪','塔克拉玛干 下雪 2026','花80元打车只送2瓶水','打车 两瓶水 电话卡','消费税新政','消费税 2027','哥伦比亚 爆炸袭击','甘肃 抗震救灾 倡议','长春大冬会 火炬传递'];
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const outdir=path.join(__dirname,'..','evidence');
(async()=>{
 for(const [qi,q] of queries.entries()){
  await sleep(2200);
  const u='https://tieba.baidu.com/mo/q/search/multsearch?rn=20&st=1&word='+encodeURIComponent(q)+'&needbrand=1&sug_type=2&pn=1&come_from=search&subapp_type=pc&_client_type=20';
  try{
   const r=await fetch(u,{headers:{'User-Agent':UA,'Referer':'https://tieba.baidu.com/f/search/res?ie=utf-8&qw='+encodeURIComponent(q)+'&tab=thread'},signal:AbortSignal.timeout(20000)});
   const t=await r.text(); fs.writeFileSync(path.join(outdir,'tieba-api-q'+(qi+1)+'.json'),t);
   let j; try{j=JSON.parse(t);}catch(e){ console.log('==',q,'non-json',r.status,t.slice(0,80)); continue; }
   if(j.no!==0){ console.log('==',q,'API err',j.no,j.error); continue; }
   const cards=j.data.card_list||[]; const hots=cards.filter(c=>c.cardInfo==='hot_topic').map(c=>c.data);
   console.log('== ['+(qi+1)+']',q,'cards='+cards.length,'hottopics='+hots.length);
   for(const h of hots) console.log('   HOT topic_id='+h.topic_id,'inter='+h.interaction_num,'title='+h.topic_title,'intro='+(h.topic_intro||'').slice(0,80));
   for(const c of cards){ const d=c.data||{}; if(!d.tid) continue; const ts=Number(d.time)*1000; const date=new Date(ts).toISOString().slice(0,10); const hot=(Number(d.time)>1797000000); console.log('   '+(hot?'*':' '),'tid='+d.tid,'date='+date,'post='+d.post_num,'like='+d.like_num,'|',(d.title||'').replace(/\s+/g,' ').slice(0,48),'|',(d.content||'').replace(/<[^>]+>|[\r\n]+/g,' ').slice(0,50)); }
  }catch(e){ console.log('==',q,'ERR',e.message); }
 }
})();