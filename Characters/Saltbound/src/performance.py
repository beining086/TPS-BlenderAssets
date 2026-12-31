"""Layered, continuous motion channels for Saltbound in model space.
Frame numbers here are zero based, contact notes handed to the game are one based.
Each track has its own time base. Markers whose height must be constant, such
as a planted foot, use monotone tangents along the constrained dimension.
"""
import math
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator, CubicHermiteSpline
from motion import REST,BODY,LOOK,RARM,LARM,RFOOT,LFOOT,clamp,smooth,X,Y,Z,V,I,add
from math import pi, sin, cos, exp
NEUTRAL={**REST,'tilt':(BODY[4]*.22,), 'pelvic_roll':(BODY[5]*.22,),
     'knee_r':(0,), 'knee_l':(0,),
     'cr':(0,0),'cl':(0,0),'wr':(0,0,0),'wl':(0,0,0),
     'dr':(0,0,0),'dl':(0,)*5,'s1':(0,0,0),'s2':(0,0,0),'neck':(0,0,0)}
class Curve:
    def __init__(self,n,neutral,keys,flow=.64,loop=False,delays=()):
        self.n=n;self.loop=loop
        p=sorted(keys)
        if p[0][0]!=0:p=[(0,*neutral)]+p
        if p[-1][0]!=n:p=p+[(n,*(p[0][1:] if loop else neutral))]
        K=np.asarray(p,'d')
        x,y=K[:,0],K[:,1:]
        if not (x[0]==0 and x[-1]==n and np.min(np.diff(x))>0 and y.shape[1]==len(neutral)):raise ValueError(p)
        # Spline acceleration matches across keys, with a continuous blend into
        # the bounded (contact) interpolant as each channel demands.
        deriv=CubicSpline(x,y,bc_type='periodic' if loop else 'clamped')(x,1)
        if loop:
            xx=np.r_[x[-2]-n,x,n+x[1]]
            yy=np.vstack((y[-2],y,y[1]))
            bounded=PchipInterpolator(xx,yy)(x,1)
        else:
            bounded=PchipInterpolator(x,y)(x,1);bounded[0]=bounded[-1]=0
        deriv=bounded+(deriv-bounded)*np.asarray(flow)
        self.spline=CubicHermiteSpline(x,y,deriv)
        self.shift=np.asarray(delays,'d') if len(delays) else None
        self.buffer={}
    def __call__(self,t):
        if t not in self.buffer:
            u=t
            if self.shift is not None:
                u=t-self.shift*(1. if self.loop else smooth(0,7,t)*smooth(self.n,self.n-7,t))
                u=u%self.n if self.loop else np.clip(u,0,self.n)
                val=np.diag(self.spline(u))
            else:
                u=u%self.n if self.loop else clamp(t,0,self.n)
                val=self.spline(u)
            self.buffer[t]=tuple(float(v) for v in val)
        return self.buffer[t]
class Act:
    def __init__(self,N,loop=False):
        self.n=N;self.loop=loop;self.channels={};self.additions=[]
    def track(self,channel,keys,flow=.64,delay=()):
        self.channels[channel]=Curve(self.n,NEUTRAL[channel],keys,flow,self.loop,delay)
        return self
    def offset(self,k,keys,flow=.64):
        self.additions.append((k,Curve(self.n,(0.,)*len(NEUTRAL[k]),keys,flow,self.loop)))
        return self
    def controls(self,t):
        C={**NEUTRAL}
        for k,fn in self.channels.items():C[k]=fn(t)
        for k,fn in self.additions:C[k]=add(C[k],fn(t))
        # Finger keys trigger the base of each digit one after another.
        # Only closure is delayed; the wrist trajectory is never filtered here.
        for k,lag in [('r',(0.2,1.3,2.2)),('l',(2.3,1.8,1.1,.5,0.))]:
            if k not in self.channels:continue
            f=self.channels[k]
            w=1. if self.loop else smooth(0,5,t)*smooth(self.n,self.n-6,t)
            C['d'+k]=tuple(x+w*(f(t-d)[-1]-f(t)[-1]) for x,d in zip(C['d'+k],lag))
        return {k:(v[0] if len(v)==1 else v) for k,v in C.items()}
    def __call__(self,t):return self.controls(t)
def contacts(act,k,keys):
    """Position a boot via heel, toe and flat-sole contacts, in cm."""
    act.track(k,keys,flow=0)
    return act
def wave(t,lo,hi):
    return math.sin(pi*clamp((t-lo)/(hi-lo)))**2
def damp(t,start,period,decay):
    delta=max(0,t-start)
    return sin(2*pi*delta/period)*exp(-delta/decay)

class Arc:
    """Direct the line of action of a shoulder, forearm and reach in world space.
    Each guide is a vector (not a target position). Reprojection preserves
    segment lengths, twist is inherited from the underlying FK tracks.
    """
    def __init__(self,side,first,last,arm,fore,reach,flow=.85):
        self.side=side; self.start=first;self.end=last
        self.arcs=[]
        for rows in (arm,fore,reach):
            data=np.array(rows,dtype='d')
            self.arcs.append((float(data[0,0]),float(data[-1,0]),
                CubicSpline(data[:,0],data[:,1:],axis=0)))
    def apply(self,act):
        def fn(t):
            C=act(t)
            pre=C.get('after')
            def after(s,c):
                if pre:pre(s,c);s.refresh()
                self.aim(s,t)
            C['after']=after
            return C
        return fn
    def aim(self,s,t):
        if not (self.start<t<self.end):return
        suffix='_'+self.side
        for i,(a,b,motion) in enumerate(self.arcs):
            w=smooth(self.start,a,t)*smooth(self.end,b,t)
            if w<=0:continue
            bone=('upperarm','lowerarm','hand')[i]+suffix
            if i<2:orig=s.q[bone]@s.d[bone]
            else:
                tip='talon_2_r' if self.side=='r' else 'middle_02_l'
                orig=s.end(tip)-s.H[bone]
            delta=orig.rotation_difference(V(motion(clamp(t,a,b))))
            if w<1:delta=I.slerp(delta,w)
            s.q[bone]=delta@s.q[bone]
            if i==2:
                for k in s.names:
                    if k.endswith(suffix) and k not in (bone,'upperarm'+suffix,'lowerarm'+suffix,'clavicle'+suffix,
                            'thigh'+suffix,'calf'+suffix,'foot'+suffix,'ball'+suffix):
                        s.q[k]=delta@s.q[k]
            s.refresh()

class Hinge:
    """Keep a single flexion axis through the elbow along an animated reach.
    The world-space guides locate a shoulder-wrist line. An independently
    authored pole and elbow angle distribute its bend about that line. This
    avoids flipping the swivel near extension and flexing the elbow sideways.
    Hand orientation drives pronation without twisting the wrist off axis.
    """
    def __init__(self,side,first,last,rows):
        data=np.asarray(rows,dtype='d')
        self.side=side;self.start=first;self.end=last
        self.a=data[0,0];self.b=data[-1,0]
        self.fn=CubicSpline(data[:,0],data[:,1:],axis=0)
    @staticmethod
    def twist(q):
        v=math.degrees(2*math.atan2(q.z,q.w))
        return (v+180.)%360.-180.
    def apply(self,fn):
        def wrapped(t):
            C=fn(t);pre=C.get('after')
            def after(s,c):
                if pre:pre(s,c);s.refresh()
                if self.start<t<self.end:
                    self.correct(s,t)
            C['after']=after
            return C
        return wrapped
    def correct(self,s,t):
        su='_'+self.side
        u,f,h=[k+su for k in ['upperarm','lowerarm','hand']]
        U=s.q[u]@s.flat[u].inverted();F=s.q[f]@s.flat[f].inverted()
        w=smooth(self.start,self.a,t)*smooth(self.end,self.b,t)
        angle,offset=self.fn(clamp(t,self.a,self.b))
        a=max(3.,float(angle));off=float(offset)
        D=V((0,0,-1))
        # Obtain the original bend to maintain C1 continuity in the transition.
        rel=U.inverted()@F
        a=a*w+(1.-w)*max(0.,-math.degrees(rel.to_euler('XYZ').x))
        Q=U@Z(w*off)
        l1,l2=s.d[u].length,s.d[f].length
        aim=Q@(D*l1+(X(-a)@D)*l2)
        target=(U@D)*l1+(F@D)*l2
        Q=aim.rotation_difference(target)@Q
        L=Q@X(-a)
        roll=self.twist(L.inverted()@F)
        grip=self.twist(L.inverted()@s.q[h])
        d=(grip-roll+180.)%360.-180.
        pronate=clamp(roll+.78*w*d,-83.,83.)
        s.q[u]=Q@s.flat[u]
        s.q[f]=L@Z(pronate)@s.flat[f]
        s.refresh()
