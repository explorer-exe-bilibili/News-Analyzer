from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math, os
ROOT=r'D:/src/repo/News-Analyzer/docs/video'
W,H=1920,1080
NAVY=(12,24,38); NAVY2=(18,38,58); CREAM=(244,240,231); INK=(19,30,45); VERM=(180,69,47); TEAL=(78,160,147); GOLD=(205,165,105)
F_TITLE=r'C:/Windows/Fonts/STSONG.TTF'
F_SERIF=r'C:/Windows/Fonts/NotoSerifSC-VF.ttf'
F_SANS=r'C:/Windows/Fonts/msyh.ttc'
F_BOLD=r'C:/Windows/Fonts/msyhbd.ttc'
def font(path,size): return ImageFont.truetype(path,size)
def gradient(w,h,c1,c2):
    im=Image.new('RGB',(w,h),c1)
    px=im.load()
    for y in range(h):
        t=y/max(1,h-1); col=tuple(int(c1[i]+(c2[i]-c1[i])*t) for i in range(3))
        for x in range(w): px[x,y]=col
    return im
# faster numpy gradient
import numpy as np
def grad(w,h,c1,c2):
    a=np.zeros((h,w,3),dtype=np.float32); t=np.linspace(0,1,h,dtype=np.float32)[:,None]
    for i in range(3): a[:,:,i]=c1[i]+(c2[i]-c1[i])*t
    return Image.fromarray(a.astype('uint8'),'RGB')
def spaced(draw,xy,text,fnt,fill,spacing=6,anchor_left=True):
    x,y=xy
    for ch in text:
        draw.text((x,y),ch,font=fnt,fill=fill); x+=draw.textlength(ch,font=fnt)+spacing
    return x
def seal(im,x,y,size=112):
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((x,y,x+size,y+size),radius=int(size*0.24),fill=VERM)
    f=font(F_TITLE,int(size*0.68)); bb=d.textbbox((0,0),'观',font=f); tw=bb[2]-bb[0]; th=bb[3]-bb[1]
    d.text((x+(size-tw)/2-bb[0],y+(size-th)/2-bb[1]-2),'观',font=f,fill=CREAM)
def wave_lines(im,color,alpha=45,cx=1600,cy=770,n=9):
    layer=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(layer)
    for k in range(n):
        r=90+k*72
        d.ellipse((cx-r,cy-r*0.62,cx+r,cy+r*0.62),outline=color+(alpha,),width=2)
    # flowing wave
    pts=[]
    for x in range(0,W+10,10):
        y=880+55*math.sin((x-100)/270.0)+18*math.sin(x/91.0)
        pts.append((x,int(y)))
    d.line(pts,fill=color+(max(alpha,40),),width=3)
    im.alpha_composite(layer) if im.mode=='RGBA' else im.paste(Image.alpha_composite(im.convert('RGBA'),layer).convert('RGB'),(0,0))
def watermark(im,ch,xy,size,color,alpha):
    base=im.convert('RGBA'); layer=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(layer)
    d.text(xy,ch,font=font(F_TITLE,size),fill=color+(alpha,))
    im.paste(Image.alpha_composite(base,layer).convert('RGB'),(0,0))
def title_card():
    im=grad(W,H,NAVY,NAVY2).convert('RGB')
    watermark(im,'澜',(1210,130),760,CREAM,16)
    wave_lines(im,(214,178,122),38,cx=1590,cy=720,n=10)
    d=ImageDraw.Draw(im)
    d.text((138,92),'东华大学 · 人工智能专业 · 专业导论实践',font=font(F_SANS,30),fill=(211,203,184))
    seal(im,140,178,118)
    d.text((288,162),'观澜',font=font(F_TITLE,160),fill=CREAM)
    spaced(d,(303,360),'G U A N L A N',font(F_BOLD,36),(217,181,127),spacing=3)
    d.line((142,472,1050,472),fill=(74,95,109),width=2)
    d.text((140,510),'让每一次舆论潮汐，都有迹可循。',font=font(F_SERIF,58),fill=(238,231,215))
    d.text((143,610),'新闻热点与舆情分析平台',font=font(F_SANS,38),fill=(171,190,198))
    # feature pills
    pills=['六平台热榜聚合','4M 全量评论洞察','AI 舆情简报']
    x=142; y=730
    f=font(F_SANS,27)
    for p in pills:
        w=int(d.textlength(p,font=f))+54
        d.rounded_rectangle((x,y,x+w,y+56),radius=28,outline=(90,112,122),width=2,fill=(20,41,60))
        d.text((x+27,y+11),p,font=f,fill=(225,219,204))
        x+=w+18
    d.text((142,838),'夏永韬 · 张皓翔     指导教师：宋晖     观澜 v1.4.0',font=font(F_SANS,28),fill=(174,187,193))
    d.text((142,892),'C++23  ·  原生 Web  ·  可本地部署',font=font(F_SANS,24),fill=(119,145,155))
    im.save(os.path.join(ROOT,'posters','title.png'))
def outro_card():
    im=grad(W,H,(12,24,38),(21,42,56)).convert('RGB')
    watermark(im,'观',(110,35),900,CREAM,13)
    wave_lines(im,(214,178,122),32,cx=1550,cy=670,n=8)
    d=ImageDraw.Draw(im)
    seal(im,144,95,76)
    d.text((242,105),'观澜 GUANLAN',font=font(F_BOLD,36),fill=(221,211,189))
    d.text((144,286),'让每一次舆论潮汐，',font=font(F_SERIF,86),fill=CREAM)
    d.text((144,404),'都有迹可循。',font=font(F_SERIF,86),fill=CREAM)
    d.text((150,570),'谢谢观看',font=font(F_SANS,42),fill=(217,181,127))
    d.line((146,676,1780,676),fill=(72,92,105),width=2)
    d.text((146,716),'夏永韬 · 后端开发      张皓翔 · 前端开发',font=font(F_BOLD,38),fill=(235,228,212))
    d.text((146,784),'东华大学 信息智能与科学学院 · 人工智能专业      指导教师：宋晖',font=font(F_SANS,29),fill=(175,190,197))
    d.text((146,842),'https://guanlan.1class.top',font=font(F_BOLD,34),fill=(217,181,127))
    d.text((146,892),'观澜 v1.4.0   ·   公开热榜聚合  /  评论洞察  /  AI 舆情简报',font=font(F_SANS,25),fill=(134,154,163))
    d.text((1738,846),'GUANLAN',font=font(F_BOLD,22),fill=(98,122,133))
    im.save(os.path.join(ROOT,'posters','outro.png'))
title_card(); outro_card()
print('title/outro written')
