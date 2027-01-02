import wave, json, os, math, array
root=r'D:/src/repo/News-Analyzer/docs/video'
w=wave.open(os.path.join(root,'audio','narration_full.wav'),'rb'); sr=w.getframerate(); n=w.getnframes(); data=array.array('h'); data.frombytes(w.readframes(n)); w.close()
tl=json.load(open(os.path.join(root,'timeline.json'),encoding='utf-8'))
print('sr',sr,'seconds',n/sr)
for sec in tl['sections']:
    a=int(sec['start']*sr); b=int(sec['end']*sr); seg=data[a:b]
    rms=math.sqrt(sum(x*x for x in seg)/len(seg)) if seg else 0; db=20*math.log10(max(rms,1e-9)/32768)
    # non-silent bounds (> -45 dB in 50ms chunks)
    step=sr//20; active=[]
    for i in range(0,len(seg),step):
        c=seg[i:i+step]; r=math.sqrt(sum(x*x for x in c)/max(1,len(c))) if c else 0
        if r>32768*0.0056: active.append(i/sr+sec['start'])
    print(sec['id'],sec['start'],sec['end'],'rms_dB',round(db,1),'speech',round(min(active),2) if active else None,'-',round(max(active)+0.05,2) if active else None)
cap=[l for l in open(os.path.join(root,'captions.ass'),encoding='utf-8-sig') if l.startswith('Dialogue:')]
print('caption_events',len(cap))
# check dialogue end times parse roughly
print('last caption',cap[-1].split(',')[1:3])