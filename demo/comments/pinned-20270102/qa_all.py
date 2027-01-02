#!/usr/bin/env python3
"""Unified QA for the pinned 2027-01-02 comment collection."""
import os, re, csv, io, json, collections, datetime
ROOT=r'D:/src/repo/News-Analyzer/demo/comments/pinned-20270102'
GROUPS=['baidu','weibo','zhihu','bilibili','douyin','cctv']
SPECIAL_STATUS={'e-20270102-456':'partial','e-20270102-491':'partial'}
SPECIAL_NOTES={
 'e-20270102-456':'百度组：公开帖覆盖“伊导弹袭以色列”部分，未找到“巴勒斯坦人欢呼雀跃”同题当天博文；视为部分可用。',
 'e-20270102-491':'百度组：贴吧84条来自同一袭击事件链公开帖（非逐字同题），与16条微博合并至100条；视为部分可用。',
}
man=json.load(open(os.path.join(ROOT,'manifest.json'),encoding='utf-8'))
rows=man['rows']
event_order=[]
pin_by_event={}
for r in rows:
    eid=r['eventId']
    if eid not in pin_by_event: event_order.append(eid)
    pin_by_event.setdefault(eid,[]).append(r)
expected_by_group={g:[] for g in GROUPS}
for eid in event_order:
    expected_by_group[pin_by_event[eid][0]['platform']].append(eid)

def normtext(s): return re.sub(r'\s+','',s or '').strip()

report={'generatedAt':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'groups':{},'totals':{},'issues':[],'warnings':[],'flags':[],'events':[]}
all_text_keys=collections.defaultdict(list)
all_csvs=0; all_events=set(); total_rows=0; total_effective=0; total_likes=0
GROUP_ORDER={g:i for i,g in enumerate(GROUPS)}

for g in GROUPS:
    gd=os.path.join(ROOT,g); expected=set(expected_by_group[g])
    srcp=os.path.join(gd,'sources.json'); src=None; src_events={}
    if os.path.exists(srcp):
        try:
            src=json.load(open(srcp,encoding='utf-8'))
            evs=src.get('events') or []
            if isinstance(evs,dict): evs=list(evs.values())
            for ev in evs:
                if isinstance(ev,dict) and ev.get('eventId'): src_events[ev['eventId']]=ev
        except Exception as e:
            report['issues'].append(f'{g}: sources.json invalid: {e}')
    files=sorted(f for f in os.listdir(gd) if f.lower().endswith('.csv')) if os.path.isdir(gd) else []
    stats={'expected':len(expected),'csvFiles':len(files),'rows':0,'effectiveRows':0,'duplicateTextRows':0,
           'uniqueEvents':0,'missingCSV':[],'unexpected':[],'statuses':{},'events':{},'issues':[],'warnings':[],
           'platforms':{},'lowCountEvents':[]}
    for f in files:
        m=re.search(r'(e-\d{8}-\d+)',f); eid=m.group(1) if m else None
        if not eid or eid not in expected:
            stats['unexpected'].append(f); stats['issues'].append('unexpected CSV '+f); continue
        raw=open(os.path.join(gd,f),'rb').read(); has_bom=raw.startswith(b'\xef\xbb\xbf')
        try: txt=raw.decode('utf-8-sig')
        except Exception:
            stats['issues'].append(f+': not valid UTF-8'); continue
        rr=list(csv.reader(io.StringIO(txt,newline='')))
        if not rr or rr[0]!=['user','platform','time','text','likes']:
            stats['issues'].append(f+': bad header '+repr(rr[0] if rr else None)); continue
        data=rr[1:]; cnt=0; dup=0; likes_sum=0; plats=collections.Counter(); seen_text=set(); bad_rows=0
        for i,row in enumerate(data,2):
            if len(row)!=5: stats['issues'].append(f'{f}:{i}: cols={len(row)}'); bad_rows+=1; continue
            user,platform,time,text,likes=row
            if not user.strip() or not time.strip() or not text.strip():
                stats['issues'].append(f'{f}:{i}: empty user/time/text'); bad_rows+=1; continue
            if not str(likes).strip().isdigit():
                stats['issues'].append(f'{f}:{i}: likes not non-negative integer: {likes!r}'); bad_rows+=1; continue
            cnt+=1; likes_sum+=int(likes); plats[platform]+=1
            nt=normtext(text)
            if nt in seen_text: dup+=1
            seen_text.add(nt)
            all_text_keys[(g,eid,platform,nt)].append((f,i,user,time))
        effective=cnt-dup
        stats['events'][eid]={'file':f,'rows':cnt,'effectiveRowsAfterBackendTextDedupe':effective,'duplicateTextRows':dup,
                              'likesSum':likes_sum,'platforms':dict(plats),'bom':has_bom,'badRows':bad_rows}
        stats['rows']+=cnt; stats['effectiveRows']+=effective; stats['duplicateTextRows']+=dup
        total_rows+=cnt; total_effective+=effective; all_csvs+=1; all_events.add(eid); total_likes+=likes_sum
        for p,n in plats.items(): stats['platforms'][p]=stats['platforms'].get(p,0)+n
        if dup:
            stats['warnings'].append(f'{f}: {dup} extra row(s) share normalized text with an earlier row (backend dedupe key=text+platform); effective {cnt}->{effective}')
    stats['uniqueEvents']=len(stats['events'])
    stats['missingCSV']=sorted(expected-set(stats['events']))
    for eid in sorted(expected):
        sev=src_events.get(eid,{}); srcstatus=sev.get('status') or ('collected' if eid in stats['events'] else 'missing')
        evdata=stats['events'].get(eid,{})
        qaStatus=SPECIAL_STATUS.get(eid,srcstatus)
        stats['statuses'][qaStatus]=stats['statuses'].get(qaStatus,0)+1
        if eid not in stats['events'] and qaStatus not in ('no_comments','blocked'):
            stats['issues'].append(f'{eid}: no CSV but status={qaStatus}')
        if eid in stats['events']:
            sc=sev.get('commentCount')
            if isinstance(sc,int) and sc!=evdata['rows']:
                stats['issues'].append(f'{eid}: sources.commentCount={sc} != csv rows={evdata["rows"]}')
            if evdata['rows']<20: stats['lowCountEvents'].append({'eventId':eid,'rows':evdata['rows']})
        elif sev.get('csv'):
            stats['issues'].append(f'{eid}: sources lists csv but CSV missing')
        prs=pin_by_event[eid]
        note=[]
        if srcstatus=='partial': note.append(str(sev.get('limitations',''))[:500])
        if eid in SPECIAL_NOTES: note.append(SPECIAL_NOTES[eid])
        cov={'group':g,'eventId':eid,'pinKeys':[x['pinKey'] for x in prs],'pinnedRank':[x['rank'] for x in prs],
             'pinTitle':prs[0]['title'],'hotlistPlatform':prs[0]['platformLabel'],
             'sourceStatus':srcstatus,'qaStatus':qaStatus,'csv':evdata.get('file',''),'rows':evdata.get('rows',0),
             'effectiveRowsAfterBackendTextDedupe':evdata.get('effectiveRowsAfterBackendTextDedupe',0),
             'duplicateTextRows':evdata.get('duplicateTextRows',0),'platforms':evdata.get('platforms',{}),
             'sourceUrls':len(sev.get('sourceUrls') or []),'notes':' '.join(note),
             'lowCountUnder20':evdata.get('rows',0)<20 and bool(evdata)}
        report['events'].append(cov)
        if qaStatus=='partial': report['flags'].append({'group':g,'eventId':eid,'rows':evdata.get('rows',0),'reason':'partial'})
        if eid in SPECIAL_NOTES: report['flags'].append({'group':g,'eventId':eid,'rows':evdata.get('rows',0),'reason':'QA-override-partial','note':SPECIAL_NOTES[eid]})
    if src is None: stats['issues'].append('sources.json missing')
    if not os.path.exists(os.path.join(gd,'README.md')): stats['issues'].append('README.md missing')
    report['issues'] += [f'{g}: {x}' for x in stats['issues']]
    report['warnings'] += [f'{g}: {x}' for x in stats['warnings']]
    report['groups'][g]=stats
    print(f"{g:8s} expected={len(expected):2d} csv={len(files):2d} unique={stats['uniqueEvents']:2d} rows={stats['rows']:4d} effective={stats['effectiveRows']:4d} dupRows={stats['duplicateTextRows']:3d} low<20={len(stats['lowCountEvents'])} statuses={stats['statuses']} issues={len(stats['issues'])} warnings={len(stats['warnings'])}")
    for eid in stats['missingCSV']: print('   missingCSV',eid)
    for x in stats['issues'][:8]: print('   ISSUE',x)
    for x in stats['warnings'][:4]: print('   WARN',x)

cross_dups={k:v for k,v in all_text_keys.items() if len(v)>1}
if cross_dups:
    report['warnings'].append(f'duplicate normalized (event,platform,text) requires cross-row dedupe: {len(cross_dups)} keys')
report['totals']={'manifestPinRows':len(rows),'expectedUniqueEvents':len(pin_by_event),'groupsWithData':sum(1 for g in GROUPS if report['groups'][g]['rows']>0),
 'csvFiles':all_csvs,'eventsWithCSV':len(all_events),'eventsWithoutCSV':sorted(set(pin_by_event)-all_events),
 'totalCommentRows':total_rows,'effectiveRowsAfterBackendTextDedupe':total_effective,'duplicateTextRows':total_rows-total_effective,
 'totalLikes':total_likes,'errors':len(report['issues']),'warnings':len(report['warnings'])}
# write coverage csv/json
os.makedirs(os.path.join(ROOT,'coverage'),exist_ok=True)
cov_fields=['group','eventId','pinKeys','pinnedRank','pinTitle','hotlistPlatform','sourceStatus','qaStatus','csv','rows','effectiveRowsAfterBackendTextDedupe','duplicateTextRows','platforms','sourceUrls','lowCountUnder20','notes']
with open(os.path.join(ROOT,'coverage.csv'),'w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cov_fields); w.writeheader()
    for ev in report['events']:
        row={k:ev.get(k,'') for k in cov_fields}
        row['pinKeys']='|'.join(ev['pinKeys']); row['pinnedRank']='|'.join(str(x) for x in ev['pinnedRank']); row['platforms']='|'.join(f'{k}:{v}' for k,v in ev['platforms'].items())
        w.writerow(row)
json.dump(report,open(os.path.join(ROOT,'qa_report.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
json.dump(report['events'],open(os.path.join(ROOT,'coverage','coverage.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
print('TOTALS',json.dumps(report['totals'],ensure_ascii=False))
print('FLAGS',len(report['flags']),[(x['eventId'],x.get('rows'),x['reason']) for x in report['flags']])
print('wrote qa_report.json, coverage.csv, coverage/coverage.json')
