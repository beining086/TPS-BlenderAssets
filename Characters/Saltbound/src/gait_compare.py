"""Show the three original and rebuilt gait cycles at their native cadences.
Identical camera, model, scene and animation clock for both sides. Plot the bone
origin's height on the same fixed vertical scale. No time-warp or interpolation.
"""
from pathlib import Path
import os,sys,json,subprocess,time
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from PIL import Image,ImageDraw
from framing import bounds
from reel import font
from stage import Stage
import rig
root=Path('work/compare')
root.mkdir(exist_ok=True,parents=True)
old=Path('work/inputs/gaits_v1.npz')
new=Path('work/poses.npz')
w,h=799,722
S=(1600,900)
C=((155,193,208),(255,156,90))
white=(237,237,226)
dull=(159,173,176)
series=[
 ('Walk',83,-30,9,'失衡逼近','抬脚前，身体先移到支撑腿上'),
 ('Limp',109,-74,8,'滞足拖行','右靴低拖，左腿屈膝接重'),
 ('Run',83,69,8,'抢步追击','屈膝蹬地后腾空，重爪跟在身后')]
camera_dist=840
def pair(name,n,angle,elev,assets,rigid):
    motions=[];hips=[];speeds=[]
    for v,(poses,meta) in enumerate(assets):
        desc=meta[name]
        p=poses[name]
        assert desc['loop'] and np.allclose(p[0],p[-1],atol=.0003)
        frames=p[np.arange(n)%(len(p)-1)]
        motions.append(frames)
        key=name+str(v)
        rigid.poses[key]=frames
        i=list(rig.joints()).index('pelvis')
        hips.append((frames[:,i]@np.array([*rig.joints()['pelvis'][0],1]))[:,2])
        speeds.append(desc['speed_cm_s'])
    view=bounds(np.concatenate(motions),[(angle,elev,(0,-21,96),0)],w/h,dist=camera_dist,edge=.062)[0]
    return view,hips,speeds
def paint(panels,hips,speeds,item,j,t):
    name,n,angle,elev,title,detail=item
    im=Image.new('RGB',S,(12,19,23))
    for i,data in enumerate(panels):im.paste(data,(i*801,75))
    ctx=ImageDraw.Draw(im)
    def tx(x,y,label,face='cn',size=19,color=white,anchor='lm'):
        ctx.text((x,y),label,font=font(face,size),fill=color,anchor=anchor)
    ctx.rectangle((33,24,37,53),fill=C[1])
    tx(53,38,'S A L T B O U N D','b',20)
    tx(294,38,'步态对照','cn',19,dull)
    tx(700,38,'0%d   /   03'%(j+1),'m',18,C[1],'rm')
    tx(800,37,title,'zh',30,white,'mm')
    tx(904,38,name.upper(),'m',20,dull)
    tx(1567,37,detail,'cn',19,white,'rm')
    for i in range(2):
        x0=801*i
        c=C[i]
        tx(x0+34,115,'V%d'%(i+1),'b',21,c)
        tx(x0+83,115,'首版' if i==0 else '重制','zh',21,c)
        tx(x0+766,115,'%d cm/s'%speeds[i],'m',19,dull,'rm')
        tx(x0+34,845,'骨盆高度','cn',18,dull)
        tx(x0+766,845,'%4.1f cm'%hips[i][t],'m',18,c,'rm')
        left=x0+134;right=x0+656
        x=np.linspace(left,right,n)
        y=845-(hips[i]-90)*2.96
        for level in (-10,0,10):
            gy=845-level*2.96
            ctx.line((left,gy,right,gy),fill=(44,56,62),width=1)
        track=list(zip(x.tolist(),y.tolist()))
        ctx.line(track,fill=(74,92,99),width=2,joint='curve')
        if t:ctx.line(track[:t+1],fill=c,width=3,joint='curve')
        v,k=track[t];ctx.ellipse((v-5,k-5,v+5,k+5),outline=(12,19,24),width=1,fill=c)
    return im
def run(test):
    assets=[(np.load(p),json.loads(p.with_suffix('.json').read_text())) for p in [old,new]]
    engine=Stage((w,h),1536,4)
    if not test:
        cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1600x900','-r','30','-i','-','-an','-c:v','libx264','-crf','15','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart','-metadata','title=盐壳 · 首版与重制步态',str(root/'Gait.mp4')]
        pipe=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    start=time.perf_counter()
    for j,item in enumerate(series):
        name,n,a,e,label,desc=item
        view,hips,speeds=pair(name,n,a,e,assets,engine)
        print(name,n,view,'pelvis range',np.round([np.ptp(q) for q in hips],2),flush=True)
        for t in ([21] if test else range(n)):
            both=[engine.draw(name+str(v),t+1,*view,offset=(0,-speeds[v]*t/30),dist=camera_dist) for v in range(2)]
            im=paint(both,hips,speeds,item,j,t)
            if test or t in (7,18,29,64):im.save(root/f'{name}_{t}.jpg',quality=95)
            if not test:pipe.stdin.write(im.tobytes())
        print('Done',name,'elapsed',round(time.perf_counter()-start,1),flush=True)
    if not test:
        pipe.stdin.close()
        assert pipe.wait()==0
        (root/'Gait.mp4').replace('Saltbound_V2_Gait.mp4')
if __name__=='__main__':run('--test' in sys.argv)
