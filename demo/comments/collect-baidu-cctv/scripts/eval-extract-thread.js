(()=>{
 const norm=s=>(s||'').replace(/\u00a0/g,' ').replace(/\r/g,'').trim();
 const out=[];
 const getDesc=(descEl)=>{
   const left=descEl?[...descEl.querySelectorAll('.comment-desc-left span')].map(s=>norm(s.innerText)):[];
   const zan=descEl?descEl.querySelector('.comment-desc-right .zan-container-dark'):null;
   let likes=0; if(zan){const t=norm(zan.innerText); if(/^\d+$/.test(t)) likes=parseInt(t,10);}
   let floor=null; const rest=[];
   for(const t of left){ if(/^第\d+楼$/.test(t)) floor=t; else if(t) rest.push(t); }
   return {floor,time:rest[0]||'',region:rest[1]||'',likes};
 };
 const items=[...document.querySelectorAll('.pb-comment-item')];
 for(const it of items){
   if(it.closest('.pb-lzl-item')) continue;
   const head=it.querySelector(':scope > .head-line.user-info .head-name');
   const cc=it.querySelector(':scope > .comment-content');
   if(!head||!cc) continue;
   const user=norm(head.innerText);
   const rich=cc.querySelector(':scope > .pb-rich-text');
   const desc=cc.querySelector(':scope > .pc-pb-comments-desc');
   const mainText=rich?norm(rich.innerText):'';
   if(user&&mainText){ const d=getDesc(desc); out.push({kind:'floor',user,text:mainText,time:d.time,region:d.region,floor:d.floor,likes:d.likes}); }
   const lzls=[...it.querySelectorAll('.lzl-wrapper .pb-lzl-item')];
   for(const l of lzls){
     const lh=l.querySelector('.head-line.user-info .head-name'); const lcc=l.querySelector(':scope > .comment-content');
     if(!lh||!lcc) continue;
     const lr=lcc.querySelector(':scope > .pb-rich-text'); const ld=lcc.querySelector(':scope > .pc-pb-comments-desc');
     const lt=lr?norm(lr.innerText):''; const lu=norm(lh.innerText);
     if(lt&&lu){ const d=getDesc(ld); out.push({kind:'reply',user:lu,text:lt,time:d.time,region:d.region,floor:null,likes:d.likes}); }
   }
 }
 return JSON.stringify({title:document.title.replace(/-百度贴吧.*$/,''),url:location.href,count:out.length,comments:out});
})()