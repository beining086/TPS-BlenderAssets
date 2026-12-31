"""Review the baked motion in model and actor space. Centimetres, degrees, frames numbered from 1.

From v2/:  python src/inspect_moves.py --work ../work --tag before --sheet
           python src/inspect_moves.py --work work --tag after --sheet
           python src/inspect_moves.py --compare before after

Reports are diagnostics for visual review, not a score. The footprint test
compares the SAME vertices on consecutive frames rather than tracking a
moving centre of pressure. A deliberate drag, skid or pivot can register.
"""
from pathlib import Path
import argparse
import json
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation
import rig

BASE=Path(__file__).resolve().parents[1]
QA=BASE/'work'/'qa'
SELECT='Idle Search Haul Alert Walk Limp Run Backpedal StrafeL StrafeR TurnL TurnR Swipe Slam Bite DeathFront'.split()
DIRECTIONS={'Walk':(0,-1),'Limp':(0,-1),'Run':(0,-1),'Backpedal':(0,1),
            'StrafeL':(1,0),'StrafeR':(-1,0)}
JOINTS=rig.joints()
NAMES=list(JOINTS)
N=len(NAMES)

def norm(v):
    return np.linalg.norm(v,axis=-1)

def unit(v):
    return v/np.maximum(1.e-9,norm(v))[...,None]

def corr(a,b):
    if min(np.std(a),np.std(b))<1.e-4: return 0.
    return float(np.corrcoef(a,b)[0,1])

def peak(y,offset=1):
    j=int(np.argmax(y))
    return [round(float(y[j]),3),j+offset]

def lag(a,b,loop):
    # For swing arcs, compare increments so that global displacement does not dominate.
    a,b=np.diff(a),np.diff(b)
    lag=max(1,min(len(a)//5,8))
    def pair(k):
        x,y=a,np.roll(b,-k)
        if not loop:
            x,y=x[lag:-lag],y[lag:-lag]
        return corr(x,y)
    values=[(pair(k),k) for k in range(-lag,lag+1)]
    best=max(values,key=lambda q:q[0]-.002*abs(q[1]))
    return [best[1],round(best[0],3)]

def segment_runs(flags):
    d=np.diff(np.r_[0,np.asarray(flags,dtype=int),0])
    return [(int(i+1),int(j)) for i,j in zip(*map(np.flatnonzero,[d==1,d==-1]))]

def angular_speed(R):
    return np.rad2deg(Rotation.from_matrix(R[1:]@R[:-1].transpose(0,2,1)).magnitude())

def arc(R):
    q=Rotation.from_matrix(R).as_quat()
    return round(float(np.rad2deg(2*np.arccos(np.clip(abs(q@q.T).min(),0.,1.)))),2)

def reversals(path,loop):
    """Isolated change-of-direction outliers. An intentional impact is a valid exception."""
    uv=np.diff(path,axis=0)
    a,b=(np.roll(uv,1,axis=0),uv) if loop else (uv[:-1],uv[1:])
    angle=np.rad2deg(np.arccos((unit(a)*unit(b)).sum(1).clip(-1.,1.)))
    acc=norm(a-b)
    where=np.flatnonzero((angle>100)&(np.minimum(norm(a),norm(b))>1.75)&(acc>6.))
    return [dict(frame=int(i)+(1 if loop else 2),angle=round(float(angle[i]),1),
                 incoming=round(float(norm(a[i])),2),outgoing=round(float(norm(b[i])),2)) for i in where]

def weighted_center(segments):
    # Coarse mass proxy. Extra mass for the enlarged right arm and shoulder.
    body={'pelvis':14,'spine_01':11,'spine_02':10,'spine_03':12,'head':7,'neck_01':1.5,
          'clavicle_r':3,'upperarm_r':5,'lowerarm_r':4.5,'hand_r':2.5,'talon_2_r':.6,
          'upperarm_l':2.4,'lowerarm_l':1.6,'hand_l':.8}
    for s in ('r','l'):
        body.update({'thigh_'+s:9.5,'calf_'+s:4.2,'foot_'+s:1.4})
    return sum(segments[b]*w for b,w in body.items())/sum(body.values())

class Skin:
    def __init__(self,path):
        src=np.load(path)
        self.points=src['P'].astype('f')
        self.weights=src['G'][:,[list(src['names']).index(n) for n in NAMES]].astype('f')
        self.labels=np.array(NAMES)[np.argmax(self.weights,axis=1)]
        h=np.c_[self.points,np.ones(len(self.points),dtype='f')]
        self.linear=(self.weights[:,:,None]*h[:,None,:]).reshape(len(h),-1)
    def deform(self,frames,mask):
        active=np.flatnonzero((self.weights[mask]>0).any(0))
        idx=(active[:,None]*4+np.arange(4)).ravel()
        w=np.ascontiguousarray(self.linear[mask][:,idx],dtype='f')
        mats=frames[:,active].transpose(0,2,1,3).reshape(-1,len(idx)).astype('f')
        return (mats @ w.T).reshape(len(frames),3,-1).transpose(0,2,1)

class Motion:
    def __init__(self,clip,frames,info,skin):
        self.clip=clip
        self.skin=skin
        self.frames=frames
        self.n=len(frames)
        self.meta=info
        self.loop=info.get('loop',False)
        assert self.n==info['frames'] and frames.shape[1:]==(N,3,4)
        seconds=np.arange(self.n)/30
        distance=seconds*float(info.get('speed_cm_s',0))
        self.delta=np.zeros((self.n,3),float)
        self.delta[:,:2]=distance[:,None]*np.array(DIRECTIONS.get(clip,(0,0)))
        yaw=-float(info.get('yaw_deg',0))*np.linspace(0,1,self.n)
        self.actor=Rotation.from_euler('z',yaw[:,None],degrees=True).as_matrix()
        self.H={};self.T={};self.R={};self.local={}
        for i,b in enumerate(NAMES):
            a,c,parent=JOINTS[b]
            m=frames[:,i].astype(float)
            self.H[b]=m[:,:,:3]@np.array(a)+m[:,:,3]
            self.T[b]=m[:,:,:3]@np.array(c)+m[:,:,3]
            self.R[b]=m[:,:,:3]
            self.local[b]=self.R[parent].transpose(0,2,1)@self.R[b] if parent else self.R[b]
        self.center=weighted_center({b:(self.H[b]+self.T[b])*.5 for b in NAMES})
        self.support={}
    def world(self,points):
        if points.ndim==2: return (self.actor@points[:,:,None])[:,:,0]+self.delta
        return points@self.actor.transpose(0,2,1)+self.delta[:,None,:]
    def shoe(self,s):
        skin=self.skin
        mask=np.isin(skin.labels,['foot_'+s,'ball_'+s]) & (skin.points[:,2]<8.)
        local=skin.deform(self.frames,mask)
        cloud=self.world(local)
        z=cloud[:,:,2]; bottom=z.min(1)
        # Require physical contact at both samples for the same tread point.
        contact=np.maximum(z[1:],z[:-1])<.45
        step=norm(np.diff(cloud[:,:,:2],axis=0))
        move=np.array([np.median(row[ok]) if np.any(ok) else 0. for row,ok in zip(step,contact)])
        heel=skin.points[mask,1]>2
        toe=skin.points[mask,1]<-13
        planted=(bottom<.45)
        sole_center=local.mean(1)
        self.support[s]=(planted,sole_center,bottom)
        full=(z[:,heel].min(1)<.45)&(z[:,toe].min(1)<.45)
        # Flat-foot segment translation with no toe-off, a stricter sliding cue.
        projected=cloud[:,:,:2].mean(1)
        shifts=[(float(norm(projected[a-1]-projected[b-1])),a,b)
                for a,b in segment_runs(full) if b-a>=2]
        return dict(low=round(float(bottom.min()),3),lift=peak(bottom),
                    touching=segment_runs(planted),flat=segment_runs(full),
                    slip=peak(move,2),flat_shift=max(shifts,default=(0,0,0)),
                    drag=segment_runs(move>.6))
    def knee(self,s):
        h,k,a=[self.H[n+'_'+s] for n in ('thigh','calf','foot')]
        bend=np.rad2deg(np.arccos(np.sum(unit(k-h)*unit(a-k),1).clip(-1,1)))
        vel=np.diff(bend)
        accel=np.diff(np.r_[vel[-1],vel] if self.loop else vel)
        return dict(angle=[round(float(bend.min()),2),round(float(bend.max()),2)],
                    delta=peak(abs(vel),2),snap=peak(abs(accel),1 if self.loop else 2))
    def metrics(self):
        p=self.H; t=self.T; r=self.R
        d={}
        d['knees']={s:self.knee(s) for s in 'rl'}
        d['boots']={s:self.shoe(s) for s in 'rl'}
        support=np.c_[self.support['r'][0],self.support['l'][0]]
        d['max_boot_span_cm']=peak(abs(self.support['r'][1][:,0]-self.support['l'][1][:,0]))
        d['step_matches']=[]
        for frame,side in self.meta.get('steps',[]):
            foot=self.support[side][2]
            i=min(len(foot)-1,max(0,frame-1))
            d['step_matches'].append(dict(frame=frame,side=side,
                                          sole_clearance_cm=round(float(foot[i]),3)))
        d['flight']=segment_runs(~np.any(support,axis=1))
        d['hips_xyz']=np.ptp(p['pelvis'],axis=0).round(2).tolist()
        d['hip_snap']=peak(norm(np.diff(p['pelvis'],n=2,axis=0)),2)
        d['mass_xyz']=np.ptp(self.center,axis=0).round(2).tolist()
        # A dynamic body need not project inside the support polygon at every frame.
        # Track lateral transfer for single support; inspect together with footfalls.
        d['support_x_cm']={}
        for i,s in enumerate('rl'):
            single=support[:,i]&~support[:,1-i]
            if np.any(single):
                shift=self.center[single,0]-self.support[s][1][single,0]
                d['support_x_cm'][s]=[round(float(np.mean(self.center[single,0])),2),
                                     round(float(np.mean(shift)),2)]
        yaw=lambda b:np.unwrap(np.arctan2(r[b][:,1,0],r[b][:,0,0]))
        d['yaw_sync']=round(corr(yaw('pelvis'),yaw('spine_03')),3)
        d['yaw_range']=[round(float(np.rad2deg(np.ptp(yaw(b)))),2) for b in ('pelvis','spine_03','head')]
        d['local_arc_deg']={b:arc(self.local[b]) for b in (
            'spine_01','spine_03','head','jaw','clavicle_r','lowerarm_r','hand_r','talon_2_r',
            'clavicle_l','lowerarm_l','hand_l','middle_02_l')}
        # Vertical displacement relative to the chest excludes rigid whole-body bobs.
        for side in 'rl':
            shoulder=p['upperarm_'+side]-p['spine_03']
            local=np.einsum('tij,ti->tj',r['spine_03'],shoulder)
            d['shoulder_excursion_'+side]=np.ptp(local,axis=0).round(3).tolist()
        d['arm_sync']=round(corr(p['hand_r'][:,1],p['hand_l'][:,1]),3)
        d['arm_lag']={s:lag(p['lowerarm_'+s][:,1],p['hand_'+s][:,1],self.loop) for s in 'rl'}
        d['wrist_depth']=[round(float(np.ptp(p['hand_'+s][:,1])),2) for s in 'rl']
        d['talon_sync']=round(corr(angular_speed(self.local['talon_1_r']),angular_speed(self.local['talon_3_r'])),3)
        d['finger_sync']=round(corr(angular_speed(self.local['index_02_l']),angular_speed(self.local['pinky_02_l'])),3)
        d['peak_deg_f']={b:peak(angular_speed(r[b]),2) for b in ('pelvis','spine_03','head','upperarm_r','lowerarm_r','hand_r','talon_2_r')}
        d['peak_cm_f']={b:peak(norm(np.diff(t[b],axis=0)),2) for b in ('head','jaw','upperarm_r','lowerarm_r','talon_2_r')}
        d['reversals']={}
        for b in ('head','lowerarm_l','lowerarm_r','middle_02_l','talon_2_r','pelvis'):
            turns=reversals(t[b],self.loop)
            if turns: d['reversals'][b]=turns
        d['plant_drift_cm']=round(max(d['boots'][s]['flat_shift'][0] for s in 'rl'),3)
        d['local_peaks']={b:peak(angular_speed(self.local[b]),2) for b in
                          ('clavicle_r','upperarm_r','lowerarm_r','hand_r','claw_2_r','talon_2_r')}
        # The relative contributions of the torso and fingers can peak well
        # before or after impact. Restrict this diagnostic to the strike.
        if self.meta.get('hits'):
            first,last=self.meta['hits'][0]
            i=max(0,first-8); j=min(self.n,last+2)
            d['strike']={}
            for b in ('pelvis','spine_03','head','jaw','upperarm_r','lowerarm_r','hand_r','talon_2_r'):
                d['strike'][b]=dict(
                    translation=peak(norm(np.diff(t[b][i:j],axis=0)),i+2),
                    rotation=peak(angular_speed(r[b][i:j]),i+2),
                    local=peak(angular_speed(self.local[b][i:j]),i+2))
        moving=np.stack([norm(np.diff(t[b],axis=0)) for b in ('head','spine_03','hand_r','hand_l','pelvis','talon_2_r')],axis=1)
        d['holds']=[ab for ab in segment_runs(moving.max(1)<.12) if ab[1]-ab[0]>=2]
        d['abrupt_stops']=[]
        for index,b in enumerate(('head','spine_03','hand_r','hand_l','pelvis','talon_2_r')):
            speed=moving[:,index]
            # A sharp deceleration is expected for a planted claw or a falling body.
            # Report the exact frame so the artist can inspect it in context.
            for i in range(2,len(speed)-2):
                if speed[i-1]>3.5 and max(speed[i:i+3])<.2*speed[i-1]:
                    d['abrupt_stops'].append([b,i+1,round(float(speed[i-1]),3)])
        d['settle']=np.max(moving[-4:],axis=0).round(2).tolist()
        if self.meta.get('hits') or 'Death' in self.clip:
            for part,labels in [('claw',['talon_1_r','talon_2_r','talon_3_r']),
                                ('head',['head','jaw']),('knee_floor',['calf_r','calf_l','thigh_r','thigh_l']),
                                ('chest',['spine_03','clavicle_r','clavicle_l']),('palm',['hand_l','index_02_l'])]:
                marked=np.isin(self.skin.labels,labels)
                geom=self.skin.deform(self.frames,marked)
                floor=geom[:,:,2].min(1); forward=-geom[:,:,1].min(1)
                d[part]=dict(low=[round(float(floor.min()),2),int(floor.argmin()+1)],
                             contact=segment_runs(floor<1.),reach=peak(forward))
        return d

def print_metrics(name,x):
    knees=x['knees']; boots=x['boots']
    boot=max(boots[s]['slip'] for s in 'rl')
    snap=max(knees[s]['snap'] for s in 'rl')
    print(f"{name:12} hip XYZ {str(x['hips_xyz']):21} knee accel {snap[0]:>5.1f}@{snap[1]:<3} "
          f"shoe {boot[0]:>5.2f}@{boot[1]:<3} flat {x.get('plant_drift_cm',0.):.2f} "
          f"yaw {x['yaw_sync']:>5.2f} arms {x['arm_sync']:>6.2f} "
          f"lags {x['arm_lag']['r'][0]:>2}/{x['arm_lag']['l'][0]:<2} "
          f"hold {x['holds']}")
    if 'claw' in x:
        print('  Floor height,frame:',{p:x[p]['low'] for p in ('claw','knee_floor','chest','head','palm')},
              'peak angular speed frames:',[v[1] for v in x['peak_deg_f'].values()])
    if name.split()[-1] in DIRECTIONS or 'Turn' in name:
        print('  Contact',*[boots[s]['touching'] for s in 'rl'],'air',x['flight'],'support x',x['support_x_cm'])
    if x.get('reversals'): print('  Inspect these reversals:',x['reversals'])
    if x.get('abrupt_stops'): print('  Inspect these stops:',x['abrupt_stops'])

def compare(tags):
    sheets=[json.loads((QA/(name+'.json')).read_text()) for name in tags]
    for k in SELECT:
        if not all(k in d for d in sheets):continue
        for label,data in zip(tags,sheets): print_metrics(label+' '+k,data[k])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,default=BASE/'work')
    parser.add_argument('--tag',default='current')
    parser.add_argument('--compare',nargs=2)
    parser.add_argument('--sheet',action='store_true')
    parser.add_argument('--focus',type=int,help='focus eight frames around this one-based frame')
    parser.add_argument('--only',nargs='+')
    arg=parser.parse_args()
    if arg.compare: return compare(arg.compare)
    QA.mkdir(exist_ok=True,parents=True)
    skin=Skin((arg.work/'sculpt.npz') if (arg.work/'sculpt.npz').is_file() else BASE/'work/sculpt.npz')
    if arg.sheet: os.environ["SALT_POSES"]=str((arg.work/"poses.npz").resolve())
    src=np.load(arg.work/'poses.npz')
    info=json.loads((arg.work/'poses.json').read_text())
    results={}
    for name in arg.only or SELECT:
        if name not in src or name not in info: continue
        move=Motion(name,src[name],info[name],skin)
        results[name]=move.metrics()
        print_metrics(name,results[name])
        if arg.sheet: sheet(move,QA/(arg.tag+'_'+name+'.png'),arg.focus)
    (QA/(arg.tag+'.json')).write_text(json.dumps(results,indent=2))
_STAGE=None
def sheet(m,path,focus=None):
    """Two locked cameras and a time-aligned graph, for manual inspection only."""
    global _STAGE
    from PIL import Image,ImageDraw,ImageFont
    if not _STAGE:
        os.environ.setdefault('LP_NUM_THREADS','2')
        import studio
        os.environ['MESA_SHADER_CACHE_DIR']=str(QA)
        _STAGE=studio.Studio((200,230),sm=480)
    _STAGE.poses[m.clip]=m.frames
    w,h=200,230
    ncols=8
    pic=Image.new('RGB',(ncols*w,2*h+208),(16,23,25))
    d=ImageDraw.Draw(pic)
    mono=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',14)
    kill=m.clip.startswith('Death')
    strike=bool(m.meta['hits'])
    height=293 if m.clip=='Slam' else 274 if kill else 238 if strike else 220
    aim=(0,-63 if kill else -43 if strike else -12,83 if kill else 127 if height>280 else 95)
    selected=np.linspace(0,m.n-1,ncols).round().astype(int)
    if focus is not None: selected=np.arange(ncols)+int(np.clip(focus-4,0,m.n-ncols))
    for j,t in enumerate(selected):
        for i,view in enumerate((-22,-84 if not kill else -67)):
            frame=_STAGE.render(m.clip,t+1,angle=view,elev=5 if not kill else 16,target=aim,height=height)
            pic.paste(frame,(j*w,i*h))
        c=(238,105,70) if any(a<=t+1<=b for a,b in m.meta['hits']) else (216,229,230)
        d.text((j*w+6,5),f'{m.clip} {t+1}',fill=c,font=mono)
    def chart(row,label,sequences):
        base=h*2+46+row*50
        d.text((5,base-28),label,font=mono,fill=(198,200,214))
        x=np.linspace(238,ncols*w-14,m.n)
        d.line((238,base,ncols*w,base),fill=(42,54,63))
        for t in selected:
            d.line((x[t],base-44,x[t],base),fill=(49,62,72))
        for c,v in zip(((237,111,65),(45,208,196),(193,185,243),(244,207,82)),sequences):
            v=np.r_[0.,v] if len(v)<m.n else v
            y=base-39*(v-v.min())/max(np.ptp(v),.1)
            d.line(list(zip(x,y)),fill=c,width=2)
    chart(0,'sole height R / L',[m.support[s][2] for s in 'rl'])
    chart(1,'elbow / wrist / claw R',[-m.H['lowerarm_r'][:,1],-m.H['hand_r'][:,1],-m.T['talon_2_r'][:,1]])
    chart(2,'hip / chest / head z',[m.H[b][:,2] for b in ('pelvis','spine_03','head')])
    chart(3,'hip / chest / arm / claw',[angular_speed(m.R[b]) for b in ('pelvis','spine_03','upperarm_r','talon_2_r')])
    pic.save(path)
if __name__=='__main__': main()
