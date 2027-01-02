#!/usr/bin/env python3
"""Trigger a fresh 24h AI report via curl.exe, poll until done/failed, save job/result audit."""
import os, sys, json, time, subprocess, tempfile, datetime, shutil
ROOT=r'D:/src/repo/News-Analyzer/demo/comments/pinned-20270102'
BASE='https://guanlan.1class.top'
CURL=shutil.which('curl.exe') or r'C:/Windows/System32/curl.exe'
TMP=os.path.join(ROOT,'_http_tmp'); os.makedirs(TMP,exist_ok=True)
STATE=os.path.join(ROOT,'report_generation_state.json'); LOG=os.path.join(ROOT,'report_generation.log')
def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def log(msg):
    line=f'[{now()}] {msg}'; print(line,flush=True)
    with open(LOG,'a',encoding='utf-8') as f: f.write(line+'\n')
def save(obj):
    tmp=STATE+'.tmp'
    with open(tmp,'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=2)
    os.replace(tmp,STATE)
def curl_json(args,timeout=120):
    fd,path=tempfile.mkstemp(prefix='report_',suffix='.json',dir=TMP); os.close(fd)
    try:
        rr=subprocess.run([CURL,'-sS','--max-time',str(timeout),'-o',path,'-w','%{http_code}']+args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        code=rr.stdout.strip().splitlines()[-1] if rr.stdout.strip() else ''
        raw=open(path,encoding='utf-8',errors='replace').read() if os.path.exists(path) else ''
        try: body=json.loads(raw) if raw.strip() else None
        except Exception: body=raw
        try: code=int(code)
        except Exception: code=0
        if rr.returncode!=0: raise RuntimeError('curl exit '+str(rr.returncode)+' '+rr.stderr[:300])
        return code,body
    finally:
        try: os.unlink(path)
        except Exception: pass
def main():
    st={'startedAt':now(),'baseUrl':BASE,'range':'24h','status':'submitting'}
    save(st)
    code,body=curl_json(['-H','Content-Type: application/json','-X','POST','-d','{"range":"24h"}',BASE+'/api/reports/generate'],timeout=60)
    log(f'POST /api/reports/generate -> HTTP {code} {str(body)[:300]}')
    if code not in (200,202) or not isinstance(body,dict) or not body.get('jobId'):
        st.update({'status':'submit_failed','httpCode':code,'response':body}); save(st); return 1
    jid=body['jobId']; st.update({'jobId':jid,'status':'queued','submittedAt':now()}); save(st)
    last=''; t0=time.time(); maxwait=780
    while True:
        code,body=curl_json([BASE+'/api/reports/jobs/'+jid],timeout=60)
        if code!=200:
            log(f'poll HTTP {code}: {str(body)[:200]}')
        elif isinstance(body,dict):
            status=body.get('status'); prog=body.get('progress'); stage=body.get('stage','')
            line=f'{jid} status={status} progress={prog} stage={stage} chars={body.get("streamChars","")} thinkingTokens={body.get("streamThinkingTokens","")}'
            if line!=last:
                log(line); last=line
                st.update({'status':status,'progress':prog,'stage':stage,'lastPolledAt':now()}); save(st)
            if status=='done':
                rep=body.get('report') or {}
                st.update({'finishedAt':now(),'finalStatus':'done','jobResult':body,
                           'report':{'id':rep.get('id'),'title':rep.get('title'),'source':rep.get('source'),'model':rep.get('model'),
                                     'generatedAt':rep.get('generatedAt'),'headline':rep.get('headline'),'summary':rep.get('summary',''),
                                     'sectionsCount':len(rep.get('sections') or []),'keySignalsCount':len(rep.get('keySignals') or []),
                                     'suggestionsCount':len(rep.get('suggestions') or []),'citedEventIdsCount':len(rep.get('citedEventIds') or []),
                                     'dataGapsCount':len(rep.get('dataGaps') or [])}})
                # verify archive top
                code2,reports=curl_json([BASE+'/api/reports'],timeout=90)
                if code2==200 and isinstance(reports,list):
                    st['archiveTop']=reports[0] if reports else None
                    st['archiveCount']=len(reports)
                    st['archiveTopMatches']=bool(reports and rep and reports[0].get('id')==rep.get('id'))
                save(st)
                log('REPORT DONE '+json.dumps(st.get('report'),ensure_ascii=False))
                log('archive count='+str(st.get('archiveCount'))+' topMatches='+str(st.get('archiveTopMatches')))
                return 0
            if status=='failed':
                st.update({'finishedAt':now(),'finalStatus':'failed','finalJob':body}); save(st)
                log('REPORT FAILED '+str(body.get('message'))); return 1
        if time.time()-t0>maxwait:
            st.update({'status':'timeout','timeoutAt':now()}); save(st); log('REPORT POLL TIMEOUT'); return 2
        time.sleep(6)
if __name__=='__main__': sys.exit(main())
