import json, os, wave, struct, math
ROOT = r'D:/src/repo/News-Analyzer/docs/video'
data = json.load(open(os.path.join(ROOT,'script.json'), encoding='utf-8'))
CFG = {
 's0': {'dur':16.5,'pre':0.6},
 's1': {'dur':31.0,'pre':0.6},
 's2': {'dur':31.5,'pre':0.5},
 's3': {'dur':22.8,'pre':0.4},
 's4': {'dur':55.5,'pre':0.5},
 's5': {'dur':48.5,'pre':0.5},
 's6': {'dur':36.0,'pre':0.4},
 's7': {'dur':18.0,'pre':0.5},
}
GAP = 0.20
# read chunk durations
def wav_info(p):
    w=wave.open(p,'rb'); info=(w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()); raw=w.readframes(w.getnframes()); w.close(); return info, raw
chunks_by_sec={}
for sec in data['sections']:
    items=[]
    for i,c in enumerate(sec['chunks'],1):
        p=os.path.join(ROOT,'audio',sec['id'],f'{i:02d}.wav')
        info,raw=wav_info(p); dur=info[3]/info[2]
        items.append({'wav':p,'info':info,'raw':raw,'dur':dur,'d':c['d'],'s':c.get('s',c['d'])})
    chunks_by_sec[sec['id']]=items
# layout
cur=0.0; timeline={'fps':30,'total':0.0,'gap':GAP,'sections':[]}
for sec in data['sections']:
    cfg=CFG[sec['id']]; start=cur; cur+=cfg['dur']
    t=start+cfg['pre']; cs=[]
    for j,c in enumerate(chunks_by_sec[sec['id']]):
        cs.append({'text':c['d'],'speech':c['s'],'start':round(t,3),'end':round(t+c['dur'],3),'dur':round(c['dur'],3)})
        t += c['dur'] + (GAP if j < len(chunks_by_sec[sec['id']])-1 else 0)
    timeline['sections'].append({'id':sec['id'],'title':sec['title'],'visual':sec['visual'],'start':round(start,3),'end':round(cur,3),'dur':cfg['dur'],'voiceStart':round(start+cfg['pre'],3),'voiceEnd':round(t,3),'chunks':cs})
timeline['total']=round(cur,3)
json.dump(timeline, open(os.path.join(ROOT,'timeline.json'),'w', encoding='utf-8'), ensure_ascii=False, indent=2)
# output wav
rate=22050; ch=1; sw=2
full=bytearray(int(round(timeline['total']*rate))*sw*ch)
for sec in timeline['sections']:
    for j,c in enumerate(sec['chunks']):
        info,raw=wav_info(os.path.join(ROOT,'audio',sec['id'],f'{j+1:02d}.wav'))
        assert info[:3]==(ch,sw,rate), (info[:3],rate)
        off=int(round(c['start']*rate))*sw*ch
        full[off:off+len(raw)] = raw
out=os.path.join(ROOT,'audio','narration_full.wav')
w=wave.open(out,'wb'); w.setnchannels(ch); w.setsampwidth(sw); w.setframerate(rate); w.writeframes(bytes(full)); w.close()
# helpers
def ts_ass(t):
    cs=int(round(t*100)); h=cs//360000; cs%=360000; m=cs//6000; cs%=6000; s=cs//100; cs%=100
    return f'{h}:{m:02d}:{s:02d}.{cs:02d}'
def ts_srt(t):
    ms=int(round(t*1000)); h=ms//3600000; ms%=3600000; m=ms//60000; ms%=60000; s=ms//1000; ms%=1000
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'
def vislen(s):
    n=0.0
    for c in s:
        n += 1.0 if ord(c)>127 else 0.52
    return n
def wrap2(s):
    # Prefer a balanced 2-line split at punctuation or spaces; otherwise split near visual midpoint.
    if vislen(s) <= 31: return s
    mids=[]; total=vislen(s); acc=0.0
    for i,ch in enumerate(s):
        acc+=1.0 if ord(ch)>127 else 0.52
        if i==len(s)-1: break
        score=abs(acc-total/2)
        if ch in '，。；：、！？—,;:': mids.append((score,i+1,'punct'))
    if mids:
        mids.sort(); best=mids[0]
        # clamp to reasonable width 12..40 CJK units
        k=best[1]
    else:
        acc=0.0; k=0
        for i,ch in enumerate(s):
            acc+=1.0 if ord(ch)>127 else 0.52
            if acc>=total/2: k=i+1; break
    # Keep closing quote with previous part
    l=s[:k].rstrip(); r=s[k:].lstrip()
    if len(l)<2 or len(r)<2: return s
    return l+chr(92)+'N'+r
# ASS
head='''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Microsoft YaHei,42,&H0017212F,&H00FFFFFF,&H14E7F0F4,&H00000000,-1,0,0,0,100,100,0.2,0,3,12,0,2,170,170,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''.replace('\\n','\n')
events=[]
srts=[]
idx=0
for sec in timeline['sections']:
    for i,c in enumerate(sec['chunks']):
        st=c['start']; en=c['end']+0.15
        if i+1 < len(sec['chunks']): en=min(en, sec['chunks'][i+1]['start']-0.03)
        en=min(en, sec['end']-0.05)
        idx+=1
        txt=wrap2(c['text']).replace('{','(').replace('}',')')
        events.append(f'Dialogue: 0,{ts_ass(st)},{ts_ass(en)},Sub,,0,0,0,,{txt}')
        srts.append(f'{idx}\n{ts_srt(st)} --> {ts_srt(en)}\n{c["text"]}\n')
open(os.path.join(ROOT,'captions.ass'),'w',encoding='utf-8-sig').write(head+chr(10).join(events)+chr(10))
open(os.path.join(ROOT,'captions.srt'),'w',encoding='utf-8').write(chr(10).join(srts))
print('total', timeline['total'], 'sections')
for sec in timeline['sections']: print(sec['id'], sec['start'], sec['end'], 'voice', sec['voiceStart'], sec['voiceEnd'])
print('wrote', out, os.path.getsize(out), 'bytes; subtitles', idx)
