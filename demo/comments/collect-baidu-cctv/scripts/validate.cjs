const fs=require('fs');
function parseCSV(s){
 const rows=[]; let row=[],f='',q=false; s=s.replace(/^\uFEFF/,'');
 for(let i=0;i<s.length;i++){const ch=s[i];
  if(q){ if(ch==='"'){ if(s[i+1]==='"'){f+='"';i++;} else q=false; } else f+=ch; }
  else { if(ch==='"'){q=true;} else if(ch===','){row.push(f);f='';} else if(ch==='\r'&&s[i+1]==='\n'){ } else if(ch==='\n'){row.push(f);rows.push(row);row=[];f='';} else f+=ch; }
 }
 if(f.length||row.length){row.push(f);rows.push(row);} return rows;
}
for(const fn of ['baidu_e-20261215-004_xiaofei.csv','baidu_e-20261215-204_dizhen.csv','baidu_e-20261215-205_zhijia.csv']){
 const s=fs.readFileSync('demo/comments/collect-baidu-cctv/'+fn,'utf8'); const rows=parseCSV(s); const bad=rows.filter(r=>r.length!==5);
 console.log('====',fn,'rows(incl header)='+rows.length,'header='+JSON.stringify(rows[0]),'badCols='+bad.length,'bytes='+Buffer.byteLength(s));
 let i=0; for(const r of rows.slice(1)){ i++; if(fn.includes('205')&&i>20) break; console.log(i, r[0]+' | '+r[2]+' | '+r[4]+' | '+r[3].replace(/\n/g,' ⏎ ').slice(0,120)); }
 const platforms=[...new Set(rows.slice(1).map(r=>r[1]))]; const likesBad=rows.slice(1).filter(r=>!/^\d+$/.test(r[4])).length; console.log('platforms',platforms,'likesBad',likesBad,'emptyText',rows.slice(1).filter(r=>!r[3]).length,'emptyUser',rows.slice(1).filter(r=>!r[0]).length);
}
