"""Two complementary cameras for every performance. Render, check and join
at 30 fps. Locomotion has calibrated world translation and yaw. Take lengths
are kept intact, with one additional stride on Run/Walk and an end hold.
"""
import os,sys,json,subprocess,time,hashlib,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from stage import Stage
from sequence import shots,keys,cutlist
from framing import bounds,DIRECTIONS
W,H,RW,RH=1920,1080,959,888
root=Path('work/reel');root.mkdir(exist_ok=True)
media=Path('work/poses.npz')
caps=json.loads(media.with_suffix('.json').read_text())
cut=cutlist(caps)
os.environ['SALT_POSES']=str(media)
D=850.
white=(235,235,222);muted=(161,180,184);orange=(245,144,74)
@lru_cache(None)
def font(name,sz):
    if name in ('zh','cn'):return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if name=='zh' else 'Regular')+'.ttc',sz,index=2)
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans'+{'m':'Mono','b':'-Bold','r':''}[name]+'.ttf',sz)
def fit(name,poses,views):
    info=caps[name];yaw=-info['yaw_deg']
    seed={'Slam':(0,-44,124),'Swipe':(0,-44,96),'Bite':(0,-58,92),'DeathFront':(0,-50,89),
          'Search':(0,-31,93),'Haul':(0,-35,93),'Alert':(0,-23,96),'Run':(0,-25,92)}
    if yaw:seed[name]=(0,-12,92)
    A=seed.get(name,(0,-18,94))
    fitted=[]
    for i,(a,e) in enumerate(views):
        sel=None;edge=.052
        center=A
        if i and name in ('Idle','Search','Haul','Alert'):
            # Frame a second, closer detail camera on the upper body.
            d=np.load('work/sculpt.npz');xyz=d['P'];groups=np.asarray(d['names'])[np.argmax(d['G'],axis=1)]
            detail={'Idle':(166,False),'Search':(162,True),'Alert':(153,True),'Haul':(157,True)}
            level,hand=detail[name]
            sel=xyz[:,2]>level
            if hand:
                sel|=np.isin(groups,['hand_l','lowerarm_l','thumb_02_l','middle_02_l','index_02_l','ring_02_l','pinky_02_l'])
            center=(3,-49,145) if hand else (0,-25,162)
            edge=.097 if name=='Idle' else .069
        X=bounds(poses,[(a,e,center,yaw)],ar=RW/RH,dist=D,edge=edge,subset=sel)[0]
        fitted.append(X)
    return fitted
def views(shot,rep):
    if rep:
        return ((28,8),(115,11)) if shot.key=='Walk' else ((-46,10),(-108,9))
    return (shot.a,shot.b)
def overlay(left,right,idx,i,p):
    shot=shots[idx];key=shot.key
    rec=caps[key];n=rec['frames'];steps=rec['steps']
    hits=rec['hits']
    canvas=Image.new('RGB',(W,H),(13,19,23));canvas.paste(left,(0,85));canvas.paste(right,(961,85))
    d=ImageDraw.Draw(canvas)
    def txt(x,y,msg,face,px,c=white,anchor='lm'):
        d.text((x,y),msg,font=font(face,px),fill=c,anchor=anchor)
    d.rectangle((37,27,42,57),fill=orange)
    txt(60,42,'S A L T B O U N D','b',22);txt(322,41,'盐 壳    /    02','zh',19,muted)
    txt(755,42,'%02d   /   %02d'%(idx+1,len(shots)),'m',19,orange,'rm')
    txt(803,41,shot.group,'cn',21,muted);txt(960,39,rec['label'],'zh',33,white,'mm')
    txt(1066,42,key.upper(),'m',21,muted)
    info='1.0 ×   原速'
    if rec['speed_cm_s']:info='移动     %d cm/s'%rec['speed_cm_s']
    elif rec['yaw_deg']:info='转向     %+d°'%rec['yaw_deg']
    txt(1880,42,info,'zh',23,white,'rm')
    txt(36,126,'01   /   全身','cn',19,muted)
    txt(998,126,'02   /   '+shot.topic,'cn',19,muted)
    txt(38,1025,'F %03d  /  %03d'%(i+1,n),'m',24)
    x0,x1=282,1433
    def where(f):return x0+(x1-x0)*(f-1)/(n-1)
    d.rectangle((x0,1023,x1,1027),fill=(63,79,85))
    xt=where(i+1);d.rectangle((x0,1023,xt,1027),fill=muted)
    for f,side in steps:
        xx=where(f)
        lit=0<=i+1-f<=2
        d.line((xx,1036,xx,1042),fill=white if lit else muted,width=2)
        txt(xx,1054,side.upper(),'m',16,orange if lit else muted,'mm')
    if hits:
        lo,hi=hits[0];live=lo<=i+1<=hi
        d.rectangle((where(lo),1018,where(hi+1),1032),fill=orange if live else (162,97,57))
        txt(1880,1025,'建议判定    F%02d – F%02d'%(lo,hi),'zh',23,orange if live else muted,'rm')
    else:txt(1880,1025,shot.mark,'cn',22,muted,'rm')
    d.rectangle((xt-2,1008,xt+2,1042),fill=white)
    return canvas
def encode(k):
    return subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','30','-i','-','-an','-c:v','libx264','-crf','15','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(root/(k+'.mp4'))],stdin=subprocess.PIPE)
def sign(a):
    return hashlib.sha256(a.tobytes()).hexdigest()
def frame(eng,shot,ff,idx,pair):
    key=shot.key;rec=caps[key]
    n=rec['frames'];loop=min(shot.repeats-1,ff//(n-1))
    i=min(n-1,ff-loop*(n-1))
    time=ff/30
    turn=-rec['yaw_deg']*i/(n-1)
    offset=tuple(np.array(DIRECTIONS.get(key,(0,0)))*rec['speed_cm_s']*time)
    a,b=[eng.draw(key,i+1,*x,offset=offset,turn=turn,dist=D) for x in pair[loop]]
    return overlay(a,b,idx,i,loop)
def run(whitelist,test):
    eng=Stage((RW,RH),1792,samples=4)
    t0=time.perf_counter()
    (root/'edit.json').write_text(json.dumps(cut,indent=1))
    for idx,shot in enumerate(shots):
        k=shot.key
        if whitelist and k not in whitelist:continue
        mark=root/(k+'.json');sig=sign(eng.poses[k])
        if not test and not whitelist and mark.exists() and json.loads(mark.read_text())['sign']==sig:continue
        lens=[fit(k,eng.poses[k],views(shot,p)) for p in range(shot.repeats)]
        count=cut[k]['count'];n=caps[k]['frames']
        print(k,'height',[[round(x[3],1) for x in pair] for pair in lens],flush=True)
        if test:
            j={'Alert':34,'Idle':27,'Search':57,'Haul':37,'Bite':28,'Slam':41,'Swipe':23,'DeathFront':40}.get(k,n//2)
            frame(eng,shot,j,idx,lens).resize((960,540),Image.Resampling.LANCZOS).save(root/('test_'+k+'.jpg'),quality=95)
            continue
        pipe=encode(k)
        for ff in range(count-shot.hold):
            im=frame(eng,shot,ff,idx,lens)
            if ff in (0,n//5,n//3,n//2,2*n//3,n-1,count-shot.hold-1):
                im.save(root/('%s_%03d.jpg'%(k,ff)),quality=94)
            data=im.tobytes()
            pipe.stdin.write(data)
        for _ in range(shot.hold):pipe.stdin.write(data)
        pipe.stdin.close();assert pipe.wait()==0
        mark.write_text(json.dumps({'sign':sig,'count':count,'views':lens}))
        print('Done',k,count,round(time.perf_counter()-t0,1),flush=True)
    if not test and all((root/(k+'.json')).exists() for k in keys):join()
def join():
    poses=np.load(media)
    for k in keys:
        desc=json.loads((root/(k+'.json')).read_text())
        assert desc['sign']==sign(poses[k]) and desc['count']==cut[k]['count'],k
    (root/'list.txt').write_text(''.join("file '"+k+".mp4'\n" for k in keys))
    times=[';FFMETADATA1','title=Saltbound 02 | 盐壳 · 动作集']
    for k in keys:
        times.extend(['[CHAPTER]','TIMEBASE=1/30','START='+str(cut[k]['start']),'END='+str(cut[k]['stop']),'title='+caps[k]['label']+'  /  '+k])
    (root/'timeline.txt').write_text('\n'.join(times)+'\n')
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(root/'list.txt'),'-i',str(root/'timeline.txt'),'-map','0:v:0','-map_metadata','1','-map_chapters','1','-c:v','copy','-movflags','+faststart','Saltbound_V2_Motion.mp4'],check=True)
if __name__=='__main__':
    if '--join' in sys.argv:join()
    else:run([x for x in sys.argv[1:] if x!='--test'],'--test' in sys.argv)
