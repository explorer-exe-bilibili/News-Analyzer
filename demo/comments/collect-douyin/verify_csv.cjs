const fs=require('fs');
const dir='demo/comments/collect-douyin';
const files=fs.readdirSync(dir).filter(f=>/^douyin_e-.*\.csv$/.test(f)).sort();
function parse(s){ const rows=[]; let row=[],cell='',q=false; for(let i=0;i<s.length;i++){ const c=s[i]; if(q){ if(c==='"'){ if(s[i+1]==='"'){ cell+='"'; i++; } else q=false; } else cell+=c; } else { if(c==='"') q=true; else if(c===','){ row.push(cell); cell=''; } else if(c==='\n'){ row.push(cell); rows.push(row); row=[]; cell=''; } else if(c==='\r'){} else cell+=c; } } if(cell!==''||row.length){ row.push(cell); rows.push(row); } return rows; }
for(const f of files){
  const s=fs.readFileSync(dir+'/'+f,'utf8'); const rows=parse(s); const data=rows.slice(1);
  const bad=data.filter(r=>r.length!==5||!r[3]||!r[2]||!r[0]);
  console.log('==',f,'bytes',fs.statSync(dir+'/'+f).size,'header',JSON.stringify(rows[0]),'datarows',data.length,'badRows',bad.length,'platforms',[...new Set(data.map(r=>r[1]))].join(','));
  for(const r of data.slice(0,3)) console.log('   ',JSON.stringify(r).slice(0,320));
  const nl=data.filter(r=>r[3].includes('\n')).length; const likes=data.map(r=>Number(r[4]));
  console.log('   multilineTexts',nl,'likesZero',likes.filter(x=>x===0).length,'maxLikes',Math.max(...likes),'uniqueUsers',new Set(data.map(r=>r[0])).size,'bom',s.charCodeAt(0)===0xFEFF);
  const times=data.map(r=>r[2]); console.log('   timeRange',times.slice().sort()[0],'..',times.slice().sort().slice(-1)[0]);
}