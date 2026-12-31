"""Synchronous review of melee attacks. 30 Hz / 60 Hz Blender evaluation."""
from stage import *
from framing import bounds
from functools import lru_cache
from PIL import ImageFont,ImageDraw
from pathlib import Path
import json,time,subprocess
root=Path('work/attack')
meta=json.loads((root/'poses.json').read_text())
plans={'Swipe': [(1,9,(0,-35,95),0),(-57,13,(0,-50,98),0)],
       'Slam':  [(2,7,(0,-30,123),0),(-72,9,(0,-53,123),0)],
       'Bite':  [(-4,8,(0,-46,95),0),(68,7,(0,-50,95),0)]}
slow={'Swipe':(12,38),'Slam':(24,50),'Bite':(16,43)}
W,H=1920,1080
RW,RH=959,888
@lru_cache(None)
def font(name,sz):
    if name in ('zh','cn'): return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if name=='zh' else 'Regular')+'.ttc',sz,index=2)
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans'+{'m':'Mono','b':'-Bold','r':''}[name]+'.ttf',sz)
def overlay(a,b,key,t,r):
    frame=1+t//2
    rec=meta[key];lo,hi=rec['hits'][0];n=rec['frames']
    live=lo<=frame<=hi
    canvas=Image.new('RGB',(W,H),(13,19,23))
    canvas.paste(a,(0,85));canvas.paste(b,(961,85))
    text=(236,235,220);muted=(154,173,176);orange=(243,143,76)
    d=ImageDraw.Draw(canvas)
    def label(x,y,msg,face,px,c=text,anchor='lm'):
        d.text((x,y),msg,font=font(face,px),fill=c,anchor=anchor)
    d.rectangle((37,27,42,57),fill=orange)
    label(60,42,'S A L T B O U N D','b',22)
    label(322,41,'盐 壳    /    02','zh',19,muted)
    label(850,42,'0'+str(1+list(plans).index(key))+'   /   03','m',19,orange,'rm')
    label(960,40,rec['label'],'zh',33,text,'mm')
    label(1066,42,key.upper(),'m',21,muted)
    label(1880,42,'1.0 ×    原速' if r==1 else '0.5 ×    慢放','zh',23,text,'rm')
    label(36,126,'01   /   正面','cn',19,muted)
    label(998,126,'02   /   斜侧','cn',19,muted)
    label(38,1025,'F %03d  /  %03d'%(frame,n),'m',24)
    label(1880,1025,'建议判定     F%02d – F%02d'%(lo,hi),'zh',23,orange if live else muted,'rm')
    x0,x1=282,1577
    def where(f):return x0+(x1-x0)*(f-1)/(n-1)
    d.rectangle((x0,1023,x1,1027),fill=(63,79,85))
    xt=where(1+t/2);d.rectangle((x0,1023,xt,1027),fill=muted)
    for f,side in rec['steps']:
        xx=where(f);d.line((xx,1036,xx,1042),fill=muted,width=2)
        label(xx,1054,side.upper(),'m',14,muted,'mm')
    d.rectangle((where(lo),1019,where(hi+1),1031),fill=orange if live else (156,92,53))
    d.rectangle((xt-2,1008,xt+2,1042),fill=text)
    return canvas
def pipe_to(file):
    return subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-an','-c:v','libx264','-crf','15','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(file)],stdin=subprocess.PIPE)
def produce(only=()):
    os.environ["SALT_POSES"]=str(root/"poses60.npz")
    r=Stage((RW,RH),1792,samples=4)
    plan={}
    for name,v in plans.items():
        plan[name]=bounds(r.poses[name][::2],v,RW/RH,dist=850.,edge=.05)
    print('Framing',plan,flush=True)
    t0=time.perf_counter();frames=0
    for key,views in plan.items():
        if only and key not in only:continue
        n=meta[key]['frames']
        start,end=slow[key]
        cache={}
        filename=root/(key+'.mp4')
        log=pipe_to(filename)
        for speed,times in [(1,range(0,n*2-1,2)),(.5,range((start-1)*2,(end-1)*2+1))]:
            for t in times:
                if t in cache:a,b=cache.pop(t)
                else:
                    a,b=[r.draw(key,t+1,*v,dist=850) for v in views]
                    if speed==1 and start<=t/2+1<=end:cache[t]=(a,b)
                frame=overlay(a,b,key,t,speed)
                if t//2+1 in (1,meta[key]['hits'][0][0]-4,meta[key]['hits'][0][1]-1) and speed==1:
                    frame.save(root/(key+'_%03d.jpg'%t),quality=94)
                log.stdin.write(frame.tobytes())
                frames+=1
            print(key,speed,frames,'time',round(time.perf_counter()-t0,1),flush=True)
        log.stdin.close();assert log.wait()==0
    (root/'order.txt').write_text(''.join("file '"+k+".mp4'\n" for k in plans))
    subprocess.run(['ffmpeg','-loglevel','error','-y','-f','concat','-safe','0','-i',str(root/'order.txt'),'-c','copy','-movflags','+faststart',str(root/'new.mp4')],check=True)
    os.replace(root/'new.mp4','Saltbound_V2_Attacks.mp4')
if __name__=='__main__':produce(sys.argv[1:])
