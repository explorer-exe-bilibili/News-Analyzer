import json, wave, os, glob
root=r'D:/src/repo/News-Analyzer/docs/video'
data=json.load(open(os.path.join(root,'script.json'),encoding='utf-8'))
total=0
for sec in data['sections']:
    ds=[]
    for i in range(1,len(sec['chunks'])+1):
        p=os.path.join(root,'audio',sec['id'],f'{i:02d}.wav')
        w=wave.open(p,'rb'); d=w.getnframes()/w.getframerate(); w.close(); ds.append(d)
    print(sec['id'],sec['title'],'sum',round(sum(ds),2),'chunks',[round(x,2) for x in ds])
    total+=sum(ds)
print('TOTAL speech',round(total,2),'min',round(total/60,2))
