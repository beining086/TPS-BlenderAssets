"""Review start and stop animation with fixed front and profile views."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import sys,time,subprocess
import numpy as np
from PIL import Image,ImageDraw
from routes import make_route
from framing import bounds
from reel import font,white,muted,orange
from stage import Stage

OUT=Path('work/review_starts')
W,H=1600,900
SIZE=(799,718)
D=870

def overlay(left,right,rec,n):
    view=Image.new('RGB',(W,H),(12,18,21))
    view.paste(left,(0,74))
    view.paste(right,(801,74))
    draw=ImageDraw.Draw(view)
    def text(x,y,s,face,pt,color=white,anchor='lm'):
        draw.text((x,y),s,font=font(face,pt),fill=color,anchor=anchor)
    x,y=487,864
    dist,v,frame,index=rec['route'][n]
    section=rec['segments'][index]
    draw.rectangle((33,24,37,52),fill=orange)
    text(53,38,'S A L T B O U N D','b',20)
    text(290,38,'根运动','cn',19,muted)
    text(800,37,rec['label'],'zh',29,white,'mm')
    text(1566,38,'1.0 ×     原速','zh',21,muted,'rm')
    text(34,109,'01   /   正面','cn',18,muted)
    text(835,109,'02   /   侧面','cn',18,muted)
    text(34,831,section['short'],'zh',24,orange)
    text(34,862,section['key']+'    F%03d'%frame,'m',18)
    text(1564,831,'%3.0f cm/s'%v,'m',24,orange,'rm')
    text(1564,862,'%5.2f m'%(dist/100.),'m',20,white,'rm')
    text(450,847,'速度','cn',17,muted,'rm')
    vel=np.array(rec['route'])[:,1]
    pts=list(zip(np.linspace(x,1348,len(vel)),y-vel/vel.max()*38.))
    for stage in rec['segments'][1:]:
        xx=pts[stage['start']-1][0]
        draw.line((xx,y+6,xx,y-46),fill=(51,69,76),width=2)
    draw.line((x,y+4,1348,y+4),fill=(46,60,65),width=1)
    draw.line(pts,fill=(99,121,127),width=2,joint='curve')
    if n:draw.line(pts[:n+1],fill=orange,width=3,joint='curve')
    xx,yy=pts[n]
    draw.ellipse((xx-5,yy-5,xx+5,yy+5),fill=(255,207,153))
    return view

def render(test=False):
    OUT.mkdir(exist_ok=True,parents=True)
    eng=Stage(SIZE,1536,4)
    start=time.perf_counter()
    if not test:
        proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-an',
              '-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-crf','15','-preset','veryfast','-movflags','+faststart',
              '-metadata','title=盐壳 · 起步与刹停',str(OUT/'preview.mp4')],stdin=subprocess.PIPE)
    count=0
    for k in ('Walk','Run'):
        rec,poses,delta=make_route(k)
        eng.poses[k]=poses
        cameras=bounds(poses,[(a,e,(0,-22,93),0) for a,e in
                 ([(-15,7),(-83,7)] if k=='Walk' else [(11,6),(-80,8)])],SIZE[0]/SIZE[1],D,.062)
        samples=set(round(v['start']-1+.54*(v['end']-v['start'])) for v in rec['segments'])
        for i in range(len(poses)):
            if test and i not in samples:continue
            views=[eng.draw(k,i+1,*spec,offset=tuple(delta[i,:2]),dist=D) for spec in cameras]
            frame=overlay(*views,rec,i)
            if i in samples:
                frame.save(OUT/f'{k}_{i:03d}.jpg',quality=95)
            if not test:proc.stdin.write(frame.tobytes())
            count+=1
            if count%50==0 or test:print(k,count,'elapsed',round(time.perf_counter()-start,2),flush=True)
        assert np.array_equal(poses,make_route(k)[1])
    if test:return
    proc.stdin.close()
    assert proc.wait()==0 and count==371
    (OUT/'preview.mp4').replace('Saltbound_V2_StartsStops.mp4')
    print('Ready',count,flush=True)

if __name__=='__main__':render('--test' in sys.argv)
