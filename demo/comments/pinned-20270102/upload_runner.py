#!/usr/bin/env python3
"""Upload pinned comment CSVs to live API via curl.exe (Cloudflare blocks Python urllib), run one job at a time."""
import os, sys, json, time, argparse, subprocess, tempfile, datetime, shutil
ROOT=r'D:/src/repo/News-Analyzer/demo/comments/pinned-20270102'
BASE='https://guanlan.1class.top'
CURL=shutil.which('curl.exe') or r'C:/Windows/System32/curl.exe'
STATE=os.path.join(ROOT,'upload_state.json'); LOG=os.path.join(ROOT,'upload_run.log'); TMP=os.path.join(ROOT,'_http_tmp')
os.makedirs(TMP,exist_ok=True)
def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def log(msg):
    line=f'[{now()}] {msg}'; print(line,flush=True)
    with open(LOG,'a',encoding='utf-8') as f: f.write(line+'\n')
def atomic_json(path,obj):
    tmp=path+'.tmp'
    with open(tmp,'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=2)
    os.replace(tmp,path)
def load_state():
    if os.path.exists(STATE):
        try: return json.load(open(STATE,encoding='utf-8'))
        except Exception: pass
    return {'startedAt':now(),'baseUrl':BASE,'events':{}}
def save_state(st): atomic_json(STATE,st)
def curl_json(args,timeout=120):
    """Run curl with response body written to temp file; return (http_code, parsed/jsonorstr or None)."""
    fd,path=tempfile.mkstemp(prefix='guanlan_',suffix='.json',dir=TMP); os.close(fd)
    try:
        cmd=[CURL,'-sS','-L','--max-time',str(timeout),'-o',path,'-w','%{http_code}']+args
        rr=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        code=rr.stdout.strip().splitlines()[-1] if rr.stdout.strip() else ''
        try: raw=open(path,encoding='utf-8').read()
        except Exception: raw=''
        try: body=json.loads(raw) if raw.strip() else None
        except Exception: body=raw
        if rr.returncode!=0: raise RuntimeError('curl exit '+str(rr.returncode)+': '+rr.stderr[:300])
        try: code_int=int(code)
        except Exception: code_int=0
        return code_int,body
    finally:
        try: os.unlink(path)
        except Exception: pass
def http_get_json(url,timeout=120): return curl_json([url],timeout)
def upload_curl(event_id,path,timeout=300):
    return curl_json(['-F','eventId='+event_id,'-F','file=@'+path,BASE+'/api/analysis/comments'],timeout)
def build_targets():
    cov=json.load(open(os.path.join(ROOT,'coverage/coverage.json'),encoding='utf-8'))
    out=[]
    order={'baidu':0,'weibo':1,'zhihu':2,'bilibili':3,'douyin':4,'cctv':5}
    for ev in sorted(cov,key=lambda x:(order.get(x['group'],9), x['eventId'])):
        if not ev.get('csv'): continue
        path=os.path.join(ROOT,ev['group'],ev['csv'])
        if not os.path.exists(path): log('WARN missing CSV '+path); continue
        out.append({'eventId':ev['eventId'],'group':ev['group'],'csv':ev['csv'],'path':path,'title':ev.get('pinTitle',''),'rowsExpected':ev.get('rows'),'effectiveExpected':ev.get('effectiveRowsAfterBackendTextDedupe')})
    return out
def fetch_event(eid):
    return http_get_json(BASE+'/api/events/'+eid,timeout=90)
def wait_job(st,eid,job_id,max_wait=2700,poll=5):
    entry=st['events'][eid]; start=time.time(); last=''
    while True:
        try: code,j=http_get_json(BASE+'/api/analysis/jobs/'+job_id,timeout=90)
        except Exception as e:
            log(f'{eid} poll exception: {e}'); code=0; j=None
        if code!=200:
            log(f'{eid} poll HTTP {code}: {str(j)[:200]}')
        elif isinstance(j,dict):
            status=j.get('status'); prog=j.get('progress'); stage=j.get('stage','')
            line=f'{eid} {job_id} status={status} progress={prog} stage={stage} chars={j.get("streamChars","")} tokens={j.get("streamTokens","")}'
            if line!=last:
                log(line); last=line
                entry.update({'status':status or 'unknown','progress':prog,'stage':stage,'lastPolledAt':now()}); save_state(st)
            if status in ('done','failed'):
                entry['finishedAt']=now(); entry['finalStatus']=status; entry['finalJob']=j
                if status=='done':
                    entry['sampleCount']=j.get('sampleCount'); entry['rowCount']=j.get('rowCount')
                    ins=j.get('insight') or {}
                    entry['insightSource']=ins.get('source'); entry['insightSummary']=ins.get('summary','')
                    try:
                        code2,ev=fetch_event(eid)
                        if code2==200 and isinstance(ev,dict):
                            ci=ev.get('commentInsight') or {}
                            entry['eventCommentCount']=len(ev.get('comments') or [])
                            entry['eventInsightSource']=ci.get('source'); entry['eventInsightSampleCount']=ci.get('sampleCount')
                            entry['eventInsightGeneratedAt']=ci.get('generatedAt'); entry['eventInsightSummary']=ci.get('summary','')
                            entry['eventInsightModel']=ci.get('model')
                        else: log(f'{eid} detail fetch HTTP {code2}')
                    except Exception as e: log(f'{eid} detail fetch exception: {e}')
                else:
                    entry['message']=j.get('message','')
                save_state(st)
                return j
        if time.time()-start>max_wait:
            entry['status']='timeout'; entry['timeoutAt']=now(); save_state(st); log(f'{eid} poll TIMEOUT after {max_wait}s'); return None
        time.sleep(poll)
def process_event(st,target):
    eid=target['eventId']; prev=st['events'].get(eid)
    if prev and prev.get('finalStatus')=='done' and prev.get('status')=='done':
        log(f'{eid} already done (job {prev.get("jobId")}); skip'); return prev
    if prev and prev.get('jobId') and prev.get('finalStatus')!='failed' and prev.get('status') not in ('failed','timeout') and prev.get('finalStatus')!='timeout':
        log(f'{eid} resume polling existing job {prev.get("jobId")}'); return wait_job(st,eid,prev['jobId'])
    entry={'eventId':eid,'group':target['group'],'csv':target['csv'],'title':target['title'],'rowsExpected':target.get('rowsExpected'),'effectiveExpected':target.get('effectiveExpected'),'status':'uploading','updatedAt':now()}
    st['events'][eid]=entry; save_state(st)
    log(f'UPLOAD {eid} file={target["csv"]} rows={target.get("rowsExpected")} effectiveExpected={target.get("effectiveExpected")}')
    try: code,resp=upload_curl(eid,target['path'])
    except Exception as e:
        entry.update({'status':'upload_failed','error':repr(e),'updatedAt':now()}); save_state(st); log(f'{eid} upload EXCEPTION {e}'); return entry
    if code not in (200,202) or not isinstance(resp,dict) or not resp.get('jobId'):
        entry.update({'status':'upload_failed','httpCode':code,'response':resp,'updatedAt':now()}); save_state(st)
        log(f'{eid} upload FAILED HTTP {code}: {str(resp)[:300]}'); return entry
    job=resp['jobId']; entry.update({'jobId':job,'status':'queued','uploadedAt':now(),'updatedAt':now()}); save_state(st)
    log(f'{eid} uploaded -> jobId={job}')
    return wait_job(st,eid,job)
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--only',default=''); ap.add_argument('--all',action='store_true'); ap.add_argument('--limit',type=int,default=0); ap.add_argument('--include-failed',action='store_true'); args=ap.parse_args()
    targets=build_targets(); by={t['eventId']:t for t in targets}
    if args.only:
        wanted=[x.strip() for x in args.only.split(',') if x.strip()]
        sel=[by[x] for x in wanted if x in by]
        for x in wanted:
            if x not in by: log('UNKNOWN/NO CSV event '+x)
    elif args.all:
        st=load_state(); sel=[]
        for t in targets:
            ent=st['events'].get(t['eventId'])
            if ent and ent.get('finalStatus')=='done' and ent.get('status')=='done': continue
            if ent and ent.get('finalStatus')=='failed' and not args.include_failed: continue
            sel.append(t)
    else: ap.error('need --only or --all')
    if args.limit: sel=sel[:args.limit]
    log('=== run start selected='+str(len(sel))+' ===')
    st=load_state()
    for t in sel:
        try: process_event(st,t)
        except Exception as e:
            eid=t['eventId']; log(f'{eid} EXCEPTION {type(e).__name__}: {e}')
            ent=st['events'].setdefault(eid,{'eventId':eid,'group':t['group'],'csv':t['csv']}); ent.update({'status':'exception','error':repr(e),'updatedAt':now()}); save_state(st)
    log('=== run end ===')
    for eid,ent in st['events'].items():
        if ent.get('jobId'): log(f"RESULT {eid} final={ent.get('finalStatus')} status={ent.get('status')} sample={ent.get('sampleCount')} insight={ent.get('eventInsightSource')}")
if __name__=='__main__': main()
