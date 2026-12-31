"""SALTBOUND | authored motion, 30 fps, model space in centimetres.
Build explicit bone frames, then solve for Blender's local rotation channels.
Control times and offsets below are relative to the first sample (FBX frame 1).
"""
from math import pi, radians, cos, sin, sqrt, atan2
from mathutils import Quaternion, Vector as V
import bpy

def X(a): return Quaternion((1.,0.,0.),radians(a))
def Y(a): return Quaternion((0.,1.,0.),radians(a))
def Z(a): return Quaternion((0.,0.,1.),radians(a))
I=Quaternion()
UP=V((0,0,1))
DOWN=-UP
ZERO=V((0,0,0))
FWD=V((0,-1,0))
def clamp(x,l=0,h=1):return min(h,max(l,x))
def smooth(a,b,x):
    u=clamp((x-a)/(b-a));return u*u*(3-2*u)
def softmin(a,b,k=1.25):
    return min(a,b)-max(k-abs(a-b),0.)**2/(4*k)
def track(keys,t):
    """Monotone cubic channel interpolation. Extrema have zero velocity."""
    if t<=keys[0][0]:return keys[0][1:]
    for i in range(1,len(keys)):
        b=keys[i]
        if b[0] < t:continue
        a=keys[i-1]
        p=keys[i-2] if i>1 else a
        n=keys[i+1] if i<len(keys)-1 else b
        dt=b[0]-a[0]; u=(t-a[0])/dt; w=u*u*(3-2*u)
        va=dt*u*(1-u)**2; vb=-dt*u*u*(1-u)
        def slope(v,a,b):
            d1=(v-a)/max(.0001,b0);d2=(b-v)/max(.0001,b1)
            return 2*d1*d2/(d1+d2) if d1*d2>0 else 0
        out=[]
        for j in range(1,len(a)):
            b0=a[0]-p[0];b1=dt; l=slope(a[j],p[j],b[j])
            b0=dt;b1=n[0]-b[0]; r=slope(b[j],a[j],n[j])
            out.append(a[j]+(b[j]-a[j])*w+va*l+vb*r)
        return tuple(out)
    return keys[-1][1:]
def add(a,b):return tuple(i+j for i,j in zip(a,b))

# Pelvis position in cm and heading, thorax pitch, side lean and heading.
BODY=(3.8,6,-12,-8,26,-10,13)
LOOK=(9,11,1,.29)
RARM=(-10,23,7,28,-11,-13,.28)
LARM=(20,18,-8,44,-27,-15,.54)
RFOOT=(1,12,0,0,-12)
LFOOT=(-3,-10,0,0,7)
REST=dict(b=BODY,h=LOOK,r=RARM,l=LARM,f=RFOOT,g=LFOOT)
def channel(name,duration,keys,t):
    if keys[0][0]>0:keys=[(0,*REST[name])]+keys
    if keys[-1][0]<duration:keys=keys+[(duration,*REST[name])]
    return track(keys,t)
def control(duration,keys,t):
    return {k:channel(k,duration,keys[k],t) if k in keys else v for k,v in REST.items()}

def xyz(angles):
    return X(angles[0])@Y(angles[1])@Z(angles[2])
zeros=(0.,0.,0.)
class Solver:
    def __init__(self,arm):
        self.names=[b.name for b in arm.data.bones]
        self.parent={b.name:b.parent.name if b.parent else None for b in arm.data.bones}
        self.h={b.name:b.head_local.copy() for b in arm.data.bones}
        self.e={b.name:b.tail_local.copy() for b in arm.data.bones}
        self.d={k:self.e[k]-self.h[k] for k in self.names}
        self.B={b.name:b.matrix_local.to_quaternion() for b in arm.data.bones}
        self.inv={k:q.inverted() for k,q in self.B.items()}
        self.flat={k:v.rotation_difference(DOWN) for k,v in self.d.items()}
    def put(self,k,q):
        p=self.parent[k]
        self.q[k]=q
        self.H[k]=self.H[p]+self.q[p]@(self.h[k]-self.h[p])
    def end(self,k):
        return self.H[k]+self.q[k]@self.d[k]
    def arm(self,S,s,ctrl,yaw,roll):
        swing,lift,abduction,bend,twist,flick,curl=ctrl
        suffix='_r' if s<0 else '_l'
        c,u,l,w=[n+suffix for n in ['clavicle','upperarm','lowerarm','hand']]
        code=suffix[-1];C=self.C
        raise_extra,reach_extra=C.get('c'+code,(0,0))
        pronate,deviate,twist2=C.get('w'+code,zeros)
        digits=C.get('d'+code,(0.,)*5)
        # Scapulohumeral rhythm. Allow the girdle to elevate and protract with the reach.
        up=clamp((swing-33)*.14+(lift-17)*.21,0,14)
        push=clamp(swing*.09-abduction*.05,-6,10)
        self.put(c,S@Z(-s*(push+reach_extra))@Y(-s*(up+raise_extra)))
        def place(correct=0.):
            a=Z(yaw+s*abduction)@X(-swing)@Y(-s*lift+.26*roll)@Z(s*twist)
            if correct:
                a=correct @ a
            fore=a@X(-bend)@Z(pronate)
            self.put(u,a@self.flat[u])
            self.put(l,fore@self.flat[l])
            self.put(w,fore@X(-flick)@Y(s*3+deviate)@Z(twist2))
            if s<0:
                for i in range(1,4):
                    curl=ctrl[6]+digits[i-1]
                    spread=(i-2)*(10-19*curl)
                    base='claw_%d_r'%i
                    self.put(base,self.q[w]@Y(spread-10*curl)@X(-8*curl))
                    self.put('talon_%d_r'%i,self.q[base]@Y(-13*curl)@X(-7*curl))
            else:
                for i,finger in enumerate(('thumb','index','middle','ring','pinky')):
                    curl=ctrl[6]+digits[i]
                    base=finger+'_01_l'
                    if i:
                        self.put(base,self.q[w]@X((i-2.5)*(6-5*curl))@Y((30+4*i)*curl))
                        self.put(finger+'_02_l',self.q[base]@Y((51+4*i)*curl))
                    else:
                        self.put(base,self.q[w]@Y(-19*curl)@X(15*curl))
                        self.put(finger+'_02_l',self.q[base]@Y(-27*curl))
        place()
        # Lift the whole chain around the shoulder if a terminal phalanx or
        # elbow would penetrate the ground. This is only active in collapses.
        if self.H[u].z>115 or not C.get('floor_correct',True):return
        fingers=['talon_%d_r'%i for i in (1,2,3)] if s<0 else [n+'_02_l' for n in ('thumb','index','middle','ring','pinky')]
        correction=I.copy()
        for n in range(5):
            probes=[(self.end(k),3.5 if s<0 else 1.35) for k in fingers]
            probes.extend([(self.end(u),9.5 if s<0 else 5.5),(self.end(l),7 if s<0 else 4.8),(self.end(w),7 if s<0 else 3.)])
            p,clearance=min(probes,key=lambda pair:pair[0].z-pair[1])
            if p.z>clearance-.01: break
            r=p-self.H[u];axis=r.cross(UP)
            if axis.length<.1:axis=V((0,-s,0))
            angle=min(.5,(clearance-p.z)/max(7.,axis.length))
            correction=Quaternion(axis,angle)@correction
            place(correction)
    def refresh(self):
        # Rebuild parent offsets in topological order, using world joint rotations.
        for k in self.names:
            if k in ('root','pelvis'):continue
            p=self.parent[k]
            self.H[k]=self.H[p]+self.q[p]@(self.h[k]-self.h[p])
    def pose(self):
        pose={k:self.inv[k]@self.q.get(self.parent[k],I).inverted()@self.q[k]@self.B[k] for k in self.names}
        return self.inv['pelvis']@(self.H['pelvis']-self.h['pelvis']),pose
    def frame(self,C):
        self.C=C
        if 'solve' in C:return C['solve'](self,C)
        x,y,z,py,pitch,roll,yaw=C['b']
        nose,ear,gaze,jaw=C['h']
        tilt=C.get('tilt',clamp(pitch*.22,-6,11))
        pelvic=Z(py)@X(tilt)@Y(C.get('pelvic_roll',roll*.22))
        self.q={'root':I,'pelvis':pelvic}
        hips=self.h['pelvis']+V((x,y,z))
        self.H={'root':ZERO,'pelvis':hips}
        legs=[]
        for s,suffix,data in [(-1,'_r',C['f']),(1,'_l',C['g'])]:
            u,l,w,b=[k+suffix for k in ('thigh','calf','foot','ball')]
            dx,dy,dz,a,angle=data
            sole=Z(angle)@X(a)
            roll_pt=V((s*2.9,-19.8,-12)) if a>0 else V((-s*.8,7.5,-12))
            ankle=self.h[w]+V((dx,dy,dz))+Z(angle)@(roll_pt-X(a)@roll_pt)
            # Compensate for the rising tread edge when rolling over the
            # ball of a boot. The kneel keys already include this offset.
            if a>0 and 'kneel' not in C:
                ankle.z-=min(.82,.038*a-.00041*a*a)*(1-smooth(45,64,a))
            hip_offset=pelvic@(self.h[u]-self.h['pelvis'])
            h=hips+hip_offset
            L1,L2=self.d[u].length,self.d[l].length
            if not C.get('collapse'):
                v=h-ankle
                reach=sqrt(max(0,(L1+L2-.4)**2-v.x*v.x-v.y*v.y))
                hips.z=softmin(hips.z,ankle.z+reach-hip_offset.z)
            legs.append((s,u,l,w,b,ankle,L1,L2,sole,angle,a))
        for s,u,l,w,b,ankle,L1,L2,sole,angle,a in legs:
            hip=hips+pelvic@(self.h[u]-self.h['pelvis'])
            twist=Z(.32*py+.68*angle+s*6+C.get('knee'+suffix,0))
            pole=twist@X(tilt)@FWD
            diff=ankle-hip; dist=clamp(diff.length,abs(L1-L2)+.15,L1+L2-.06); direction=diff.normalized()
            along=(L1*L1-L2*L2+dist*dist)/(2*dist)
            knee=hip+direction*along+(pole-direction*pole.dot(direction)).normalized()*sqrt(max(0,L1*L1-along*along))
            # Kneeling fall hands position control from boot IK to the knee
            # as the knees contact the floor, then swings the femur around it.
            if 'kneel' in C:
                mix,angle_k=C['kneel']
                kdir=V((s*5.6,sin(radians(angle_k+1*s))*44.7,-cos(radians(angle_k+1*s))*44.7))
                knee=hip+(knee-hip).normalized().lerp(kdir.normalized(),mix).normalized()*L1
                shank=V((s*(6 if s<0 else 1),44,ankle.z-knee.z))
                ankle=knee+(ankle-knee).normalized().lerp(shank.normalized(),mix).normalized()*L2
            for k,vec in ((u,knee-hip),(l,ankle-knee)):
                self.put(k,(twist@self.d[k]).rotation_difference(vec)@twist)
            self.put(w,sole)
            self.put(b,sole@X(-min(14,max(0,a)*.3)))
        S=Z(yaw)@X(pitch)@Y(roll)
        self.put('spine_01',pelvic.slerp(S,.44)@xyz(C.get('s1',zeros)))
        self.put('spine_02',pelvic.slerp(S,.78)@xyz(C.get('s2',zeros)))
        self.put('spine_03',S)
        G=Z(gaze)@X(nose)@Y(ear)
        self.put('neck_01',S.slerp(G,.57)@X(8-20*smooth(-55,-90,pitch))@xyz(C.get('neck',zeros)))
        self.put('head',G)
        self.put('jaw',G@X(22*jaw-13))
        self.arm(S,-1,C['r'],yaw,roll)
        self.arm(S,1,C['l'],yaw,roll)
        if 'after' in C:
            C['after'](self,C)
            self.refresh()
        return self.pose()

def bake(arm,solver,name,N,fn):
    act=bpy.data.actions.new('AS_Saltbound_'+name)
    act.use_fake_user=True
    curves={k:[] for k in [*solver.names,'location']}
    for t in range(N+1):
        d,rotations=solver.frame(fn(t))
        curves['location'].append(d)
        for key,q in rotations.items():
            if curves[key] and q.dot(curves[key][-1])<0:q.negate()
            curves[key].append(q)
    for key,channel in curves.items():
        bone='pelvis' if key=='location' else key
        prop='location' if key=='location' else 'rotation_quaternion'
        for i in range(len(channel[0])):
            f=act.fcurves.new('pose.bones["%s"].%s'%(bone,prop),index=i,action_group=bone)
            f.keyframe_points.add(N+1)
            f.keyframe_points.foreach_set('co',[x for t,v in enumerate(channel) for x in (1+t,v[i])])
            for p in f.keyframe_points:p.interpolation='LINEAR'
            f.update()
    return act


def blank(N,label,loop=False,speed=0,turn=0,hits=(),steps=(),notes=''):
    return dict(label=label,frames=N+1,loop=loop,speed_cm_s=speed,yaw_deg=turn,
                hits=list(hits),steps=list(steps),notes=notes)
def clips():
    import importlib,os
    mods=os.getenv('SALT_MODULES','acting,locomotion,combat,collapse').split(',')
    for name in mods:
        m=importlib.import_module(name)
        yield from m.clips(blank)

def build(arm):
    bpy.context.scene.render.fps=30
    bpy.context.scene.render.fps_base=1.
    for b in arm.pose.bones:b.rotation_mode='QUATERNION'
    solver=Solver(arm)
    out={}
    for name,meta,fn in clips():
        act=bake(arm,solver,name,meta['frames']-1,fn)
        out[act.name]=meta
    return out
