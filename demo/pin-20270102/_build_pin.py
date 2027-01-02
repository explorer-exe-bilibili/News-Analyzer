import json, os, datetime, csv, shutil
T=os.environ.get('TEMP') or os.environ.get('TMP')
src=os.path.join(T,'guanlan_hotnews_current.json')
j=json.load(open(src,encoding='utf-8'))
order=['baidu','weibo','zhihu','bilibili','douyin','cctv']
name_map={'baidu':'百度热搜','weibo':'微博','zhihu':'知乎','bilibili':'B站','douyin':'抖音','cctv':'央视新闻'}
rows=[]; manifest=[]
for p in order:
    items=j['platforms'].get(p,{}).get('items',[])
    sel=[]
    for it in items:
        if not isinstance(it,dict): continue
        try: r=int(it.get('rank',0))
        except Exception: r=0
        t=it.get('title','')
        if 1<=r<=10 and t: sel.append((r,it))
    sel.sort(key=lambda x:x[0])
    last=-1
    for r,it in sel:
        if r==last: continue
        last=r
        rows.append({'platform':p,'rank':r,'title':it['title']})
        manifest.append({'pinKey':f'{p}-{r}','platform':p,'platformLabel':name_map.get(p,p),'rank':r,'title':it['title'],'url':it.get('url',''),'eventId':''})
now=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
pin={'updatedAt':j.get('updatedAt',''),'pinnedAt':now,'source':'hotnews snapshot top10 per platform','rows':rows}
base='demo/pin-20270102'
json.dump(pin,open(os.path.join(base,'top10_pin.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
json.dump({'snapshotUpdatedAt':j.get('updatedAt',''),'pinnedAt':now,'count':len(rows),'rows':manifest},open(os.path.join(base,'pinned_rows.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
with open(os.path.join(base,'pinned_rows.csv'),'w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['pinKey','platform','platformLabel','rank','title','url','eventId']); w.writeheader(); w.writerows(manifest)
shutil.copyfile(src,os.path.join(base,'source_hotnews_snapshot.json'))
print('snapshot',j.get('updatedAt'),'pinnedAt',now,'rows',len(rows))
for p in order: print(p, sum(1 for r in rows if r['platform']==p))
json.dump(manifest,open(os.path.join(T,'guanlan_pin_manifest.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
print('first',manifest[0]); print('last',manifest[-1])