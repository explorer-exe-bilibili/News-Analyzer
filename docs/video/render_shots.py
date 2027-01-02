#!/usr/bin/env python3
"""Render the 观澜 4:20 project video shots and assemble the final MP4."""
import os, sys, json, subprocess, math, time, argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
ROOT = r'D:/src/repo/News-Analyzer/docs/video'
FF = r'C:/Users/explorer/bin/ffmpeg.exe'
FP = r'C:/Users/explorer/bin/ffprobe.exe'
SHOTDIR = os.path.join(ROOT, 'shots')
STILLDIR = os.path.join(ROOT, 'stills')
os.makedirs(SHOTDIR, exist_ok=True)
FPS = 30
CREAM = '0xF4F0E7'
NAVY = '0x0C1826'

# kind: still / video. img_size is (w,h) of the still after optional pre-crop.
# zoom: [z0,z1]; focus: normalized x/y within zoomable image.
SHOTS = [
 dict(id='00_title', dur=16.5, kind='still', src='posters/title.png', img_size=(1920,1080),
      zoom=(1.0,1.05), fx=(0.46,0.50), fy=(0.47,0.50), fi=0.50, fo=0.30, cin=NAVY, cout=CREAM),
 dict(id='10_terminal', dur=16.3, kind='video', src='segments/local_terminal.mp4', ss=0.0,
      crop='2560:1440:0:0', fi=0.18, fo=0.16, cin=CREAM, cout=CREAM),
 dict(id='11_local_browser', dur=14.7, kind='still', src='stills/local_browser.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.06,0.28), fy=(0.08,0.20), fi=0.18, fo=0.16, cin=CREAM, cout=CREAM),
 dict(id='20_overview', dur=21.3, kind='still', src='stills/overview.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.05,0.28), fy=(0.08,0.20), fi=0.18, fo=0.15, cin=CREAM, cout=CREAM),
 dict(id='21_overview_lower', dur=10.2, kind='still', src='stills/overview.png', img_size=(2560,1440),
      zoom=(1.01,1.045), fx=(0.05,0.28), fy=(0.10,0.30), fi=0.15, fo=0.16, cin=CREAM, cout=CREAM),
 dict(id='30_event_detail', dur=22.8, kind='still', src='stills/event_detail.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.08,0.28), fy=(0.05,0.18), fi=0.18, fo=0.16, cin=CREAM, cout=CREAM),
 dict(id='40_comment_intro', dur=4.1, kind='still', src='stills/comment_insight_top.png', img_size=(2560,1440),
      zoom=(1.01,1.045), fx=(0.10,0.28), fy=(0.10,0.22), fi=0.12, fo=0.12, cin=CREAM, cout=CREAM),
 dict(id='41_comment_modal', dur=17.1, kind='still', src='stills/comment_modal_upload.png', img_size=(1500,844),
      zoom=(1.0,1.045), fx=(0.10,0.28), fy=(0.08,0.20), fi=0.15, fo=0.15, cin=CREAM, cout=CREAM),
 dict(id='42_comment_insight', dur=18.0, kind='still', src='stills/comment_insight_top.png', img_size=(2560,1440),
      zoom=(1.02,1.045), fx=(0.08,0.28), fy=(0.08,0.22), fi=0.15, fo=0.15, cin=CREAM, cout=CREAM),
 dict(id='43_comment_distribution', dur=7.6, kind='still', src='stills/comment_distribution.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.10,0.28), fy=(0.08,0.20), fi=0.13, fo=0.13, cin=CREAM, cout=CREAM),
 dict(id='44_comment_representative', dur=8.7, kind='still', src='stills/comment_representative.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.10,0.28), fy=(0.10,0.24), fi=0.13, fo=0.18, cin=CREAM, cout=CREAM),
 dict(id='50_report_top', dur=10.7, kind='still', src='stills/report_top.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.10,0.28), fy=(0.08,0.18), fi=0.16, fo=0.13, cin=CREAM, cout=CREAM),
 dict(id='51_report_a', dur=8.0, kind='still', src='stills/report_sections_a.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.10,0.28), fy=(0.08,0.20), fi=0.13, fo=0.12, cin=CREAM, cout=CREAM),
 dict(id='52_report_b', dur=6.5, kind='still', src='stills/report_sections_b.png', img_size=(2560,1440),
      zoom=(1.01,1.045), fx=(0.10,0.28), fy=(0.08,0.20), fi=0.12, fo=0.12, cin=CREAM, cout=CREAM),
 dict(id='53_report_c', dur=5.8, kind='still', src='stills/report_sections_c.png', img_size=(2560,1440),
      zoom=(1.02,1.045), fx=(0.10,0.28), fy=(0.10,0.22), fi=0.12, fo=0.12, cin=CREAM, cout=CREAM),
 dict(id='54_report_hero', dur=5.6, kind='still', src='stills/report_top.png', img_size=(2560,1440),
      zoom=(1.12,1.16), fx=(0.82,0.86), fy=(0.22,0.32), fi=0.16, fo=0.14, cin=CREAM, cout=CREAM),
 dict(id='55_report_d', dur=11.9, kind='still', src='stills/report_sections_d.png', img_size=(2560,1440),
      zoom=(1.0,1.045), fx=(0.10,0.28), fy=(0.08,0.22), fi=0.14, fo=0.16, cin=CREAM, cout=CREAM),
 dict(id='60_arch_overview', dur=9.3, kind='still', src='../flowcharts/simple/04-system-overview-simple.png', img_size=(1600,900),
      zoom=(1.0,1.03), fx=(0.02,0.15), fy=(0.03,0.14), fi=0.13, fo=0.12, cin=CREAM, cout=CREAM),
 dict(id='61_arch_code', dur=7.9, kind='still', src='../flowcharts/simple/00-code-structure-simple.png', img_size=(1600,900),
      zoom=(1.0,1.03), fx=(0.03,0.15), fy=(0.03,0.12), fi=0.12, fo=0.12, cin=CREAM, cout=CREAM),
 dict(id='62_arch_tasks', dur=9.7, kind='still', src='../flowcharts/simple/04-system-overview-simple.png', img_size=(1600,900),
      zoom=(1.30,1.33), fx=(0.86,0.87), fy=(0.57,0.58), fi=0.13, fo=0.12, cin=CREAM, cout=CREAM),
 dict(id='63_arch_async', dur=9.1, kind='still', src='../flowcharts/simple/03-report-async-simple.png', img_size=(1600,900),
      zoom=(1.0,1.035), fx=(0.03,0.16), fy=(0.04,0.15), fi=0.13, fo=0.18, cin=CREAM, cout=CREAM),
 dict(id='70_outro', dur=18.0, kind='still', src='posters/outro.png', img_size=(1920,1080),
      zoom=(1.0,1.04), fx=(0.46,0.50), fy=(0.46,0.50), fi=0.30, fo=0.65, cin=CREAM, cout=NAVY),
]

def ease_linear(p): return p
def ease_inout(p): return f'({p})*({p})*(3-2*({p}))'

def render_still(shot):
    out=os.path.join(SHOTDIR, shot['id']+'.mp4')
    dur=shot['dur']; N=int(round(dur*FPS))
    src=os.path.join(ROOT, shot['src'])
    iw,ih=shot['img_size']
    # base crop from original still if needed
    srcw, srch = (2560,1600) if shot['src'].startswith('stills/') else ((1920,1080) if shot['src'].endswith(('title.png','outro.png')) else (1600,900))
    pre = f'crop={iw}:{ih}:0:0,' if (srcw,srch)!=(iw,ih) else ''
    q=f'(on/{N-1})'
    p=ease_inout(q)
    z0,z1=shot['zoom']; fx0,fx1=shot['fx']; fy0,fy1=shot['fy']
    z=f'{z0}+({z1}-{z0})*({p})'
    fx=f'{fx0}+({fx1}-{fx0})*({p})'
    fy=f'{fy0}+({fy1}-{fy0})*({p})'
    fp=os.path.join(ROOT,'temp')+f'/{shot["id"]}.txt'
    vf=(pre+f"zoompan=z='{z}':x='(iw-iw/zoom)*({fx})':y='(ih-ih/zoom)*({fy})':d=1:s=1920x1080:fps=30"
        +f",format=yuv420p,fade=t=in:st=0:d={shot['fi']}:color={shot['cin']},fade=t=out:st={dur-shot['fo']:.3f}:d={shot['fo']}:color={shot['cout']}")
    cmd=[FF,'-y','-hide_banner','-loglevel','error','-loop','1','-framerate','30','-i',src,'-frames:v',str(N),'-filter_complex',vf,'-an','-c:v','libx264','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-r','30','-movflags','+faststart',out]
    r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    if r.returncode!=0:
        raise RuntimeError(shot['id']+' ffmpeg failed: '+r.stderr[-1200:])
    return shot['id'],N,os.path.getsize(out)

def render_video(shot):
    out=os.path.join(SHOTDIR, shot['id']+'.mp4'); dur=shot['dur']; N=int(round(dur*FPS))
    src=os.path.join(ROOT, shot['src'])
    vf=(f"crop={shot.get('crop','')},scale=1920:1080:flags=lanczos,fps=30,format=yuv420p,"
        f"fade=t=in:st=0:d={shot['fi']}:color={shot['cin']},fade=t=out:st={dur-shot['fo']:.3f}:d={shot['fo']}:color={shot['cout']}")
    cmd=[FF,'-y','-hide_banner','-loglevel','error','-ss',str(shot.get('ss',0)),'-i',src,'-frames:v',str(N),'-vf',vf,'-an','-c:v','libx264','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-r','30','-movflags','+faststart',out]
    r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    if r.returncode!=0: raise RuntimeError(shot['id']+' ffmpeg failed: '+r.stderr[-1200:])
    return shot['id'],N,os.path.getsize(out)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--only',default=''); ap.add_argument('--assemble',action='store_true'); ap.add_argument('--jobs',type=int,default=4); args=ap.parse_args()
    shots=SHOTS
    if args.only:
        wanted=set(args.only.split(',')); shots=[s for s in shots if s['id'] in wanted]
    if not args.assemble:
        t0=time.time()
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            futs=[]
            for sh in shots:
                fn=render_video if sh['kind']=='video' else render_still
                futs.append(ex.submit(fn,sh))
            for f in as_completed(futs):
                try:
                    sid,N,size=f.result(); print('OK',sid,N,'frames',size,'bytes')
                except Exception as e:
                    print('ERROR',e); raise
        print('rendered in',round(time.time()-t0,1),'s')
    if args.assemble:
        # verify all
        total=0
        for sh in SHOTS:
            p=os.path.join(SHOTDIR,sh['id']+'.mp4')
            if not os.path.exists(p): raise RuntimeError('missing shot '+sh['id'])
            total += int(round(sh['dur']*FPS))
        print('expected frames',total,'seconds',total/FPS)
        lst=os.path.join(ROOT,'temp','concat_list.txt')
        with open(lst,'w',encoding='utf-8') as f:
            for sh in SHOTS:
                f.write("file '"+os.path.join(SHOTDIR,sh['id']+'.mp4').replace('\\','/')+"'\n")
        silent=os.path.join(ROOT,'temp','video_silent.mp4')
        cmd=[FF,'-y','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i',lst,'-c','copy','-movflags','+faststart',silent]
        r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        if r.returncode!=0: raise RuntimeError('concat failed '+r.stderr[-1500:])
        final=os.path.join(ROOT,'观澜_项目介绍_4分20秒.mp4')
        # run from ROOT so the ass path has no colon/escaping problems
        cmd=[FF,'-y','-hide_banner','-loglevel','error','-i',silent,'-i','audio/narration_full.wav',
             '-filter_complex','[0:v]ass=captions.ass[v];[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]',
             '-map','[v]','-map','[a]','-c:v','libx264','-preset','medium','-crf','17','-pix_fmt','yuv420p','-r','30',
             '-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart','-shortest',final]
        r=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        if r.returncode!=0: raise RuntimeError('final mux failed '+r.stderr[-2000:])
        print('FINAL',final,os.path.getsize(final),'bytes')

if __name__=='__main__':
    main()
