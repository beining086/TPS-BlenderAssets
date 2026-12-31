"""Saltbound • locomotion studies, 30 Hz, centimetres. No root translation.

Each contact is a discrete boot print in a translating (or rotating) frame.
The lower body follows the marked prints. Impact, balance, arm drag and
attention use separate cyclic curves with different timing and accents.
"""
from math import sin, cos, radians, pi
from motion import smooth, clamp, track, Z, V

def cyclic(rows,t,period):
    """C1 circular Hermite, including across the cut. Each channel has
    independent slopes, with a small tangent on asymmetric reversals."""
    t=t%period
    i=0
    while i<len(rows) and rows[i][0]<=t:i+=1
    def key(k):
        cycles,j=divmod(k,len(rows))
        return (rows[j][0]+cycles*period,*rows[j][1:])
    p,a,b,n=map(key,(i-2,i-1,i,i+1))
    d=b[0]-a[0];u=(t-a[0])/d
    w=u*u*(3.-2.*u)
    v0=d*u*(1.-u)**2
    v1=-d*u*u*(1.-u)
    def tangent(p,a,b,j):
        x=(a[j]-p[j])/(a[0]-p[0])
        y=(b[j]-a[j])/(b[0]-a[0])
        m=(b[j]-p[j])/(b[0]-p[0])
        if x*y<=0:return .25*m
        return clamp(m,-2.45*min(abs(x),abs(y)),2.45*min(abs(x),abs(y)))
    return tuple(a[k]+w*(b[k]-a[k])+v0*tangent(p,a,b,k)+v1*tangent(a,b,n,k)
                 for k in range(1,len(a)))

# The first value describes the sweep of a foot in the world, the second
# the sole's rise above its support plane, the third its lateral excursion.
SWINGS={
  'drag':[(0,0,0,0),(.26,.12,.04,.27),(.47,.32,.22,.73),(.73,.82,1,1),(.92,.99,.35,.1),(1,1,0,0)],
  'march':[(0,0,0,0),(.22,.11,.63,.49),(.47,.44,1,1),(.77,.9,.38,.53),(.91,.99,.13,.07),(1,1,0,0)],
  'dash':[(0,0,0,0),(.19,.043,.78,.65),(.32,.14,1,.98),(.50,.46,.81,.8),(.75,.87,.41,.26),(.94,.995,.09,.04),(1,1,0,0)],
  'step':[(0,0,0,0),(.20,.12,.44,.29),(.50,.54,1,1),(.82,.95,.49,.48),(1,1,0,0)],
  'give':[(0,0,0,0),(.16,.041,.35,.42),(.43,.39,.93,1),(.60,.74,1,.76),(.86,.98,.4,.26),(1,1,0,0)]
}
def rocker(pitch,angle):
    # Ankle displacement under roll around a fixed heel / metatarsal.
    a=radians(pitch)
    c=cos(a); d=sin(a)
    radius=-19.8 if a>0 else 7.5
    pad=min(.82,.038*pitch-.00041*pitch**2)*(1-smooth(45,64,pitch)) if a>0 else 0.
    return Z(angle)@V((0,radius*(1-c)-12*d,radius*(-d)-12*(1-c)-pad))

def boot(t,N,steps,s,vel,rate):
    # frame, support duration, local x/y of the flat boot at contact, toe
    # direction, landing pitch, toe-off pitch, flight height, arc, profile.
    t=t%N
    i=0
    while i<len(steps) and steps[i][0]<=t:i+=1
    a,span,x0,y0,h0,land,take,height,bow,mode=steps[i-1]
    b,_,x1,y1,h1,touch,*_=steps[i%len(steps)]
    if i==0:a-=N
    if i==len(steps):b+=N
    def world(x,y,f):
        return Z(rate*f)@V((x,y,0.))+vel*f
    p0=world(x0,y0,a)
    angle=h0+rate*a
    if t<=a+span:
        ph=(t-a)/span
        pitch=land*(1-smooth(0,.21,ph))+take*smooth(.63 if mode!='dash' else .46,1,ph)
        point=p0
        rise=side=0.
    else:
        u=(t-a-span)/(b-a-span)
        dist,rise,side=track(SWINGS[mode],u)
        # Blend world-space ankle trajectories from toe-off to heel strike.
        # Interpolating the sole directly would kick the knees at pitch zero.
        if mode=='dash':
            dist=smooth(0,1,u**1.06)
            rise=16*u*u*(1-u)**2*(1.4-.93*u)
        elif mode!='drag':
            dist=smooth(0,1,u**(.99 if mode=='march' else 1.08))
            rise=16*u*u*(1-u)**2*(1.06-.54*(u-.32))
        angle0=h0+rate*a;angle1=h1+rate*b
        start=p0+rocker(take,angle0)
        end=world(x1,y1,b)+rocker(touch,angle1)
        point=start.lerp(end,dist)
        angle+=(h1+rate*b-angle)*smooth(.035,.95,u)
        if mode=='dash':
            pitch=track([(0,take),(.22,64),(.38,61),(.72,22),(.93,touch-3),(1,touch)],u)[0]
        elif mode=='march':
            pitch=track([(0,take),(.17,take+7),(.48,22),(.80,touch-2),(1,touch)],u)[0]
        elif mode=='drag':
            pitch=track([(0,take),(.19,take+3),(.6,7),(.88,touch+1),(1,touch)],u)[0]
        else:
            pitch=track([(0,take),(.31,take*.48),(.74,touch*.65),(1,touch)],u)[0]
        point.z+=height*rise
        point-=rocker(pitch,angle+s*side*8)
        minimum=.02 if mode=='drag' and height<4 else .74
        rise=max(minimum*smooth(0,.07,u)*smooth(1,.93,u),point.z)/height
    foot=Z(-rate*t)@(point-vel*t)
    foot.x+=s*side*bow
    if mode=='step':foot.y-=side*4
    return (foot.x-s*19.6,foot.y,rise*height,pitch,angle-rate*t+s*side*8)

class Phrase:
    def __init__(self,name,N,label,speed,notes,r,l,body,thorax,look,right,left,wrist,
                 dx=0,dy=-1,turn=0):
        self.name=name
        self.N=N
        self.label=label
        self.speed=speed
        self.turn=turn
        self.notes=notes
        self.vel=V((dx,dy,0))*(speed/30.)
        self.rate=-turn/N
        self.feet=(r,l)
        self.events=sorted([(a[0]+1,s) for steps,s in [(r,'r'),(l,'l')] for a in steps])
        self.curves=dict(hip=body,chest=thorax,look=look,right=right,left=left,fine=wrist)
        self.keys=[self.sample(t) for t in range(N)]
        self.refine()
        if name=='Run':
            self.refine()
            # A supple follow-through at the end of the fast arcs. Filter
            # the authored controls, leaving the foot constraints unchanged.
            for field in ('r','l','cr','cl','wr','wl','dr','dl','s1','s2'):
                src=[C[field] for C in self.keys]
                for j,C in enumerate(self.keys):
                    C[field]=tuple(sum(src[(j+k)%N][q]*w for k,w in
                                      ((-2,.08),(-1,.23),(0,.38),(1,.23),(2,.08)))
                                   for q in range(len(src[j])))

    def __call__(self,t):
        return self.keys[t%self.N]

    def refine(self):
        """Distribute abrupt knee bends over the approach to a footfall.

        Solve a small cyclic least-squares problem. The unknowns are vertical
        hip compliance and the trajectory of each FREE boot. Stance samples
        remain locked. Linearize knee angle analytically by the cosine rule,
        then smooth flexion with a penalty on discrete angular acceleration.
        """
        import numpy as np
        from scipy.linalg import solve
        from motion import X,Y
        N=self.N
        I=np.eye(N)
        lap=2*I-np.roll(I,1,0)-np.roll(I,-1,0)
        run=self.name=='Run'
        L1,L2=45.29,46.29
        # Corrections are also smoothed in time. This avoids moving the jerk
        # from the knee into the hip or into the supporting ankle.
        def smoother(strength):
            K=np.linalg.inv(I+strength*lap)
            return K@K
        hip=smoother(2.2 if run else 1.3)*(.72 if run else 1.5)
        flight=smoother(.54)*2.45
        total=7*N
        A=np.zeros((2*N,total))
        b=np.zeros((2*N,))
        F=[]
        for i,k in enumerate('fg'):
            s=-1 if i==0 else 1
            leg=[]
            for C in self.keys:
                x,y,z,py=C['b'][:4]
                foot=C[k];dx,dy,dz,pitch,yaw=foot
                ankle=V((s*19.6+dx,dy,12+dz))+rocker(pitch,yaw)
                q=Z(py)@X(C['tilt'])@Y(C['pelvic_roll'])
                h=V((x,y,103+z))+q@V((10.8*s,0.,0.))
                leg.append(ankle-h)
            v=np.asarray(leg)
            bend=np.arccos(np.clip(((v*v).sum(1)-L1*L1-L2*L2)/(2*L1*L2),-.985,.985))
            jac=-v*(180/pi/(L1*L2*np.sin(bend)))[:,None]
            rows=slice(i*N,(i+1)*N)
            A[rows,:N]=(-jac[:,2,None]*hip)
            height=np.array([c[k][2] for c in self.keys])
            air=np.minimum(1,np.maximum(0,height*.53))
            M=flight*air[:,None]
            F.append(M)
            for a in range(3):
                col=N*(1+i*3+a)
                A[rows,col:col+N]=jac[:,a,None]*M
            # Local flexion penalty. Keep the rapid impact in the run.
            kappa=.96 if run else 1.5
            A[rows]=kappa*lap@A[rows]
            b[rows]=-kappa*lap@np.degrees(bend)
        x=A.T@solve(A@A.T+np.eye(2*N),b,assume_a='pos')
        vertical=hip@x[:N]
        for i,k in enumerate('fg'):
            delta=F[i]@x[(1+3*i)*N:(4+3*i)*N].reshape(3,N).T
            for j,C in enumerate(self.keys):
                old=C[k]
                new=np.array(old[:3])+delta[j]
                new[2]=max(new[2],min(.68,old[2]))
                C[k]=(*new,*old[3:])
        for j,C in enumerate(self.keys):
            b=C['b']
            C['b']=(*b[:2],b[2]+float(vertical[j]),*b[3:])

    def sample(self,t):

        t=t%self.N
        def row(name,dt=0):
            return cyclic(self.curves[name],t+dt,self.N)
        # Hip: position, rotation (yaw, anterior tilt, obliquity), knee poles.
        x,y,z,heading,tilt,oblique,kr,kl=row('hip')
        # Bias the centre of mass opposite the load. When the heavy side
        # leads a sidestep, carry the pelvis farther across the free leg.
        dx,dz={'Run':(1.5,6.),'Walk':(2.,2.7),'Backpedal':(3.3,4.9),
               'Limp':(3.1,3.3),'StrafeR':(3.8,4.1),'StrafeL':(0.,3.7),
               'TurnL':(1.4,5.2),'TurnR':(2.3,5.7)}[self.name]
        x+=dx
        z+=dz
        if self.name=='StrafeL':x+=.35*(x-1)
        if self.name=='StrafeR':x+=.42*(x+1)
        if self.name=='Backpedal':x+=.36*(x-1)
        # Ribcage, shrug & reach. Positive Z yaw advances the right shoulder.
        pitch,roll,yaw,shrugR,reachR,shrugL,reachL=row('chest')
        eye,ear,focus,jaw=row('look')
        def carry(k,delay):
            swing,spread,arc,elbow,twist,flick=row(k)
            prev=row(k,-delay)
            lag=prev[0]+prev[3]-swing-elbow
            bend=clamp(elbow+.74*lag,9,99)
            return swing,spread,arc,bend,twist,clamp(flick+.36*lag,-36,21)
        R=carry('right',2.82 if self.name!='Run' else 1.42)
        L=carry('left',1.54 if self.name!='Run' else .93)
        # Independent pronation, deviation and finger tension.
        pronR,devR,twistR,clenchR,pronL,devL,twistL,clenchL=row('fine')
        if self.name=='Run':
            # Blend through the apex of the faster arm swings. A single
            # hard reversal on a long claw would travel several inches.
            def lagged(v,k):
                a,b=row(k,-1.1),row(k,1.1)
                return tuple(.72*x+.14*(y+z) for x,y,z in zip(v,a,b))
            R=lagged(R,'right')
            L=lagged(L,'left')
        # Drag the lumbar rotation behind the pelvis. Thoracic flexion and
        # the neck react separately to the acceleration at footfall.
        hipLag=row('hip',-2.1)
        chestLag=row('chest',-1.6)
        faceLag=row('look',-1.4)
        lumbar=(.36*(hipLag[4]-tilt)-2,.26*(hipLag[5]-oblique),.39*(hipLag[3]-heading))
        rib=(1.8+.38*(chestLag[0]-pitch),.31*(chestLag[1]-roll),.22*(chestLag[2]-yaw))
        neck=(3.4+.31*(faceLag[0]-eye),.38*(faceLag[1]-ear),.22*(faceLag[2]-focus))
        # The claws splay under acceleration. Finger closing starts at the
        # little finger, thumb last. Keep the hand readable at game distance.
        dr=tuple((row('fine',q)[3]-clenchR)*.85+v for q,v in ((-1.5,-.07),(-.45,.01),(1.1,.045)))
        dl=tuple((row('fine',q)[7]-clenchL)*.85+v for q,v in ((-2,-.06),(-1,-.08),(0,.01),(.65,.055),(1.35,.08)))
        return dict(b=(x,y,z,heading,pitch,roll,yaw),tilt=tilt,pelvic_roll=oblique,
                    h=(eye,ear,focus,jaw),r=(*R,clenchR),l=(*L,clenchL),
                    f=boot(t,self.N,self.feet[0],-1,self.vel,self.rate),
                    g=boot(t,self.N,self.feet[1], 1,self.vel,self.rate),
                    knee_r=kr,knee_l=kl,cr=(shrugR,reachR),cl=(shrugL,reachL),
                    wr=(pronR,devR,twistR),wl=(pronL,devL,twistL),dr=dr,dl=dl,
                    s1=lumbar,s2=rib,neck=neck)

def walk():
    # Heel, acceptance, sling past the supporting leg, catch with the other
    # foot. He takes the second pair of steps too fast and barely recovers.
    return Phrase('Walk',82,'失衡逼近',92,'四次交替落脚。右肩沉下，左手试探，第二次右脚着地后突然抢步。',
      [(0,22,-13,-24,-12,-7,24,8,4,'march'),(43,19,-15,-23,-16,-4,18,6,5,'drag')],
      [(18,27,12,-32,3,-13,40,10,4,'march'),(58,27,11,-30,8,-11,37,11,3,'march')],
      # Pelvis and knee tracking.
      [(0, 0,1,-11,  9, 8,-2,-2,0),(4,-3,2,-16, 8,11, 1,-3,1),
       (11,-5,5,-10,-1, 7, 5,-4,5),(16,-2,5,-11,-8, 5, 1,-1,2),
       (21, 4,3,-14,-9, 6,-4, 0,0),(28, 8,3,-9,-5, 8,-6, 3,-1),
       (34, 7,7,-6, 3,11,-4, 4,-2),(40, 3,6,-9,11,10, 0,-1,0),
       (44,-2,2,-15,10,11, 3,-5,1),(48,-5,-1,-19,4,14,5,-5,2),
       (54,-3,-3,-13,-6,10,3,-3,4),(58,2,-5,-15,-11,7,-1,1,0),
       (62, 6,-5,-17,-10,5,-5,1,-2),(68,9,-1,-10,-4,8,-6,3,-2),
       (74,7,2,-6, 3,8,-4,6,-1),(79,3,2,-8,9,7,-3,0,0)],
      [(0,24,-8,-10,-3,-3,5,4),(5,31,-11,-12,-8,-4,7,7),
       (11,33,-13,-7,-5,1,6,8),(20,24,-7,14,4,8,0,1),
       (26,22,-2,20,9,6,-2,-3),(35,20,-5,7,5,1,2,1),
       (42,25,-10,-13,-2,-4,9,6),(49,34,-13,-13,-9,-5,10,8),
       (54,36,-13,-2,-5,0,9,10),(62,27,-5,19,5,7,1,1),
       (69,24,1,19,10,6,-3,-3),(76,20,0,8,4,1,0,1)],
      [(0,7,11,5,.36),(4,10,14,3,.22),(8,17,13,0,.48),(15,8,4,-5,.57),
       (23,5,-6,-1,.34),(31,1,-7,0,.18),(36,-2,-9,2,.16),
       (40,8,13,8,.45),(44,6,17,6,.41),(51,21,16,3,.73),(57,12,9,-4,.51),
       (63,7,2,-2,.38),(70,4,-3,3,.23),(77,5,6,5,.31)],
      [# Heavy arm recoils late. The wrist continues after the elbow brakes.
       (1,-23,26,14,26,-9,-15),(8,-28,25,17,15,-2,-24),(14,-11,23,9,12,-7,-23),
       (21,10,22,2,14,-15,-14),(27,13,21,3,28,-23,-1),(33,1,22,8,37,-17,6),
       (40,-12,24,12,20,-7,-8),(48,-28,31,15,24,-1,-23),(54,-15,33,13,11,-5,-32),
       (61,7,27,8,14,-11,-19),(68,12,21,3,23,-18,-11),(73,8,19,2,41,-23,6),
       (78,-4,23,8,32,-17,-3)],
      [(0,30,18,-6,42,-20,-18),(7,38,21,-9,36,-19,-17),(12,38,23,-10,43,-27,-1),
       (19,15,21,-3,60,-27,-5),(26,-5,24,10,69,-16,-2),(34,2,21,4,46,-9,-18),
       (41,27,18,-3,19,-12,-28),(48,52,18,-9,24,-23,-17),(54,49,16,-5,40,-17,1),
       (61,8,22,3,68,-28,-5),(69,-13,25,12,47,-17,-19),(77,0,19,-2,29,-17,-31)],
      [(1,-13,3,-6,.37,12,-9,-6,.42),(9,9,-8,7,.18,22,-5,6,.15),
       (17,21,-4,14,.26,-4,2,-4,.36),(25,10,7,3,.56,-19,8,-10,.77),
       (34,-8,12,-9,.69,-12,12,-3,.67),(42,-17,4,-8,.44,21,2,7,.36),
       (52,7,-11,4,.08,28,-10,14,.12),(58,18,-6,11,.34,14,-2,8,.8),
       (67,11,8,4,.61,-19,10,-9,.66),(76,-9,9,-4,.51,-4,4,-6,.5)])

def clips(blank):
    for build in (walk,limp,run,back,strafe_left,strafe_right,left_turn,right_turn):
        p=build()
        yield p.name,blank(p.N,p.label,loop=True,speed=p.speed,turn=p.turn,
                           steps=p.events,notes=p.notes),p

def limp():
    # The right foot can accept weight but cannot push off. After the long
    # left-leg support, the toes rasp over the floor, then hook forward.
    return Phrase('Limp',108,'滞足拖行',49,'右腿拖地，左腿代偿。右脚第二次拖回前会短暂停顿。',
      [(0,24,-15,-9,-19,-1,16,3.2,4,'drag'),(51,20,-17,-8,-24,1,15,2.7,4,'drag')],
      [(17,37,10,-24,4,-9,27,9,3,'march'),(65,46,12,-30,8,-11,31,10,5,'march')],
      [(0,0,-2,-16,1,9,-2,4,-2),(6,-3,-1,-24,0,15,3,3,0),
       (12,-3,1,-21,-4,14,4,3,1),(19,5,-2,-17,-13,8,-1,0,-3),
       (25,10,-5,-14,-14,5,-5,2,-4),(32,11,0,-10,-8,6,-7,-2,-4),
       (40,9,4,-11,-6,7,-8,-2,-4),(48,4,-1,-14,4,12,-3,5,-2),
       (53,-2,-3,-22,5,16,4,5,0),(58,-3,-3,-27,1,17,5,3,2),
       (64,1,-6,-21,-11,11,1,1,3),(70,8,-8,-18,-15,9,-4,-2,-1),
       (78,12,-5,-10,-11,5,-6,-4,-4),(86,11,3,-8,-7,5,-7,-2,-6),
       (94,10,7,-10,-6,9,-8,-2,-4),(102,7,4,-13,1,11,-4,6,-1)],
      [(2,31,-11,-5,-6,-2,4,6),(8,43,-17,-9,-9,-3,11,10),
       (17,36,-14,1,-5,2,8,9),(27,27,-6,18,0,4,4,2),
       (38,23,-7,14,-2,3,3,-1),(46,26,-5,7,1,1,1,0),
       (53,34,-10,-8,-4,-3,5,7),(59,46,-19,-11,-11,-2,10,11),
       (68,39,-14,4,-6,3,10,10),(76,28,-8,19,-2,7,4,4),
       (85,21,-6,21,3,6,1,0),(94,24,-5,16,2,5,-2,0),(103,29,-7,4,-2,-1,4,4)],
      [(1,15,14,3,.21),(9,27,24,1,.69),(14,28,16,-1,.77),(20,11,6,-7,.53),
       (33,3,1,-2,.24),(44,8,9,3,.29),(51,6,13,2,.2),(56,16,22,4,.41),
       (61,35,19,8,.9),(66,33,21,4,.76),(72,16,14,-3,.44),(85,3,4,-10,.21),
       (89,-3,-7,-21,.34),(95,4,-11,-19,.26),(101,11,7,1,.38)],
      [(0,-17,27,9,25,-5,-17),(9,-20,28,18,13,-5,-30),(17,-7,25,13,12,-2,-22),
       (25,7,23,6,14,-9,-12),(31,5,24,5,23,-16,-3),(39,-4,26,10,29,-18,-4),
       (50,-14,26,11,12,-8,-24),(56,-23,34,17,19,-7,-29),(65,-8,32,18,11,0,-33),
       (75,11,26,9,12,-6,-14),(85,15,23,6,34,-19,3),(95,-2,25,6,37,-21,0),
       (102,-11,24,7,32,-14,-12)],
      [(1,28,22,-8,46,-21,1),(9,54,24,-4,32,-12,-14),(15,57,22,0,18,-9,-18),
       (26,32,23,4,24,-15,1),(35,11,20,-7,42,-21,-8),(44,9,17,-19,71,-28,-15),
       (54,28,24,-11,66,-36,-6),(62,48,31,6,31,-9,-18),
       (69,33,36,13,16,-6,-9),(77,12,27,5,28,-12,-19),(89,-4,23,12,53,-21,-5),
       (98,6,21,-3,57,-21,-2)],
      [(2,-7,-2,-6,.25,11,2,3,.46),(13,16,-10,7,.11,24,-8,11,.12),
       (27,15,2,5,.28,-1,7,5,.51),(35,6,6,-6,.48,-9,12,-10,.72),
       (44,-18,5,-9,.56,-21,7,-14,.81),(57,-17,-11,6,.17,21,0,-4,.19),
       (65,6,-14,12,.1,25,-12,11,.13),(76,22,-4,1,.28,5,-4,4,.46),
       (88,15,9,4,.65,-11,7,-4,.86),(101,-11,8,-9,.37,-14,6,-8,.61)])

def run():
    # A compressed, pitched sprint. Each lurch has its own contact and
    # suspension interval. Peak leg recovery occurs just after toe-off.
    return Phrase('Run',41,'抢步追击',284,'重臂后拖后向前兜起。右脚短促承重，第二步加速。',
      [(0,7,-8,-29,-7,-5,42,29,5,'dash'),(21,7,-11,-27,-10,-4,45,32,4,'dash')],
      [(10,8,9,-31,3,-8,49,34,3,'dash'),(30,8,8,-28,6,-8,48,31,5,'dash')],
      [(0,2,-1,-13,13,12,-4,-1,1),(3,-1,-2,-18,4,16,3,-4,2),
       (7,-1,0,-14,-8,11,6,0,3),(9,1,2,-11,-14,9,3,1,0),
       (13,5,3,-17,-9,10,-5,3,-4),(17,4,4,-14,6,13,-6,4,-3),
       (19,4,2,-10,13,12,-4,2,-1),(22,1,-1,-15,10,14,-1,0,2),
       (24,-2,-4,-20,2,16,4,-2,3),(27,-1,-5,-15,-9,13,5,-1,4),
       (29,1,-5,-11,-14,11,2,0,2),(33,5,-4,-18,-7,10,-4,4,-3),
       (37,6,-1,-14,5,10,-6,3,-3),(39,4,0,-10,11,11,-5,0,0)],
      [(0,29,-8,-15,-3,-6,9,9),(4,36,-10,-11,-7,-2,10,7),
       (9,32,-8,11,3,7,1,0),(13,32,-3,21,7,9,-3,-7),
       (18,29,-4,1,2,0,4,-2),(21,31,-6,-16,-3,-4,9,6),
       (25,39,-14,-14,-9,-4,10,12),(29,37,-10,8,1,7,3,2),
       (34,31,-6,24,11,10,-4,-7),(38,29,-6,6,2,2,2,1)],
      [(2,4,13,-3,.43),(5,11,8,0,.73),(10,8,2,4,.51),(15,5,-2,0,.68),
       (18,3,4,-2,.44),(22,5,17,-5,.61),(26,15,16,0,.81),(31,6,6,7,.68),
       (35,7,3,2,.72),(39,2,7,-3,.46)],
      [(2,-40,29,15,32,-9,-25),(5,-30,28,18,10,-5,-29),
       (10,18,21,6,13,-13,-14),(14,18,19,4,53,-25,-2),
       (17,-6,23,11,64,-18,3),(22,-39,31,20,38,-5,-15),
       (26,-31,32,16,15,-2,-36),(31,17,21,6,13,-14,-18),
       (34,24,18,1,48,-23,-4),(37,-1,22,6,67,-22,5)],
      [(0,36,15,-3,53,-19,-6),(4,49,18,-8,64,-23,-16),
       (9,-9,30,6,84,-19,1),(13,-42,38,13,63,-12,-8),
       (17,-18,21,13,27,-12,-32),(21,35,18,-4,42,-18,-19),(24,47,17,-3,46,-25,-5),
       (30,15,33,6,68,-20,2),(35,-29,36,16,58,-11,-9),(38,-6,22,7,28,-11,-31)],
      [(1,-16,-5,-8,.34,14,4,6,.41),(6,5,-10,7,.12,22,-9,9,.2),
       (12,19,2,4,.27,-15,8,-9,.75),(16,6,9,-2,.55,-18,11,-8,.68),
       (21,-15,-3,-8,.38,10,2,7,.43),(27,14,-11,4,.12,29,-13,10,.13),
       (33,18,4,9,.33,-12,5,-4,.59),(37,1,8,-7,.66,-9,8,-2,.83)])

def back():
    # A backward search for purchase with the toe. The left palm screens
    # the face as the right elbow winds up beside the body.
    return Phrase('Backpedal',78,'探步后撤',69,'先用脚尖探地，向后撤两次。护住面部，同时把右爪收向体侧。',
      [(0,24,-14,29,-19,19,-7,8,5,'give'),(39,25,-16,33,-17,24,-5,9,3,'give')],
      [(21,23,15,18,10,13,-6,11,3,'give'),(61,21,13,14,10,15,-9,10,5,'give')],
      [(0,0,3,-12,-8,4,1,3,-3),(5,-4,6,-16,-5,7,4,3,-3),(13,-5,4,-12,3,8,6,2,2),
       (19,0,2,-14,9,11,0,0,0),(25,5,0,-18,7,9,-4,2,-2),(32,8,-2,-13,1,6,-6,3,-4),
       (37,4,0,-12,-8,4,-5,2,-1),(43,-5,3,-19,-10,7,3,4,0),(51,-4,7,-12,0,7,5,-1,2),
       (59,2,7,-14,8,8,0,0,3),(65,8,4,-17,10,7,-6,3,1),(73,6,1,-12,-2,5,-5,2,-4)],
      [(0,23,-10,10,-2,1,3,5),(7,17,-13,14,-5,3,10,8),(16,22,-10,1,-2,-2,6,9),
       (24,26,-5,-17,4,-9,5,10),(34,20,-4,-12,9,-8,2,5),
       (43,14,-11,7,7,-2,6,5),(51,20,-12,1,3,-4,9,8),
       (60,29,-6,-12,-3,-8,9,11),(69,28,-4,-8,-4,-5,3,7),(74,26,-6,1,-2,-1,1,7)],
      [(2,9,13,-7,.37),(10,3,14,-1,.68),(19,10,6,0,.53),(26,13,2,3,.44),
       (34,3,-11,13,.35),(39,0,-14,20,.32),(44,6,4,3,.48),(52,10,15,-2,.68),
       (61,15,12,-7,.39),(69,11,9,-5,.23),(75,8,8,-2,.26)],
      [(1,7,23,8,29,-19,-14),(10,14,26,17,37,-18,-7),(17,0,31,22,43,-12,2),
       (26,-19,34,22,33,-6,-17),(34,-13,39,18,22,2,-29),
       (42,13,35,24,31,-7,-20),(51,19,27,17,48,-18,-14),
       (63,-8,26,12,33,-8,-16),(71,-6,28,10,22,-13,-21)],
      [(1,26,20,-9,61,-31,2),(9,55,23,-10,85,-31,4),(14,57,24,-9,87,-29,9),(21,48,20,-4,63,-16,-8),
       (27,50,19,-1,44,-5,-14),(35,43,23,-7,41,-19,-21),
       (44,8,24,-12,43,-31,-21),(52,17,25,-17,74,-38,6),(61,43,23,-4,51,-17,-15),
       (70,26,21,-9,65,-24,-6),(75,34,17,-9,46,-28,-2)],
      [(3,2,2,-4,.57,15,3,6,.38),(14,15,8,6,.18,26,-7,-9,.12),
       (23,2,-4,11,.29,13,-12,2,.36),(34,-15,-11,-4,.59,-12,6,12,.62),
       (44,-4,-4,-6,.81,10,11,-3,.79),(53,13,8,6,.59,25,4,-11,.37),
       (64,-6,-7,-1,.27,-4,-9,4,.15),(71,-16,-4,-7,.32,6,-3,8,.28)],dy=1)

def strafe_left():
    # The uninjured leg leads. The monster drives away from the mass of
    # the claw. The right boot scrapes in a catch-up, not a crossing step.
    return Phrase('StrafeL',72,'左移包抄',44,'左脚跨出，右脚迟滞赶上。视线始终偏向目标。',
      [(15,24,-12,9,-7,8,17,5,2,'step'),(51,25,-12,10,-6,7,16,6,2,'step')],
      [(0,21,30,-11,18,-4,6,11,2,'step'),(36,22,31,-9,20,-6,4,13,3,'step')],
      [(0,-1.1,0.9,-16,5,9,1,-1,4),(6,9.2,1.2,-20,8,11,-5,4,0),(12,7.2,1.5,-13,11,8,-6,8,-3),
       (18,2.3,1,-13,5,6,-3,2,-3),(24,-3.2,2.5,-18,-2,9,4,-3,1),
       (30,-4.9,3.5,-16,1,12,6,-5,6),(35,-0.4,3.4,-14,6,11,2,-3,2),
       (41,9.3,1.8,-18,11,9,-4,5,0),(48,8.6,1.4,-11,14,5,-8,6,-3),(54,3.8,1.1,-13,9,6,-4,0,-4),
       (60,-3,3.4,-20,2,10,3,-2,0),(66,-5.4,4.7,-17,3,12,6,-4,5)],
      [(0,32,-6,-1,-6,-3,5,6),(7,31,-3,8,-6,-1,7,5),(14,26,-1,13,-2,0,4,-2),
       (22,23,-10,7,4,4,1,-1),(29,29,-13,-7,2,2,8,6),
       (36,31,-14.3,-3,-3,-2,11,9),(42,26,-6.5,7,-6,-4,9,8),(46,21,-5,13,-8,-4,6,7),
       (55,20,-7,15,-6,-1,2,-3),(63,32,-15,1,3,6,4,1),(68,35,-11,-4,1,2,5,5)],
      [(1,10,15,14,.35),(8,15,9,11,.54),(16,7,3,8,.36),(22,4,8,4,.24),
       (28,8,16,10,.28),(33,8,14,26,.56),(38,12,11,24,.63),(43,13,6,21,.64),(51,1,-5,7,.36),
       (61,11,9,3,.24),(66,16,11,7,.44)],
      [(0,-15,33,16,23,-7,-21),(8,-8,40,26,17,0,-29),(17,-2,34,21,25,-13,-16),
       (26,13,23,9,32,-21,-6),(32,7,24,11,35,-17,-1),(39,-4,32,21,17,-6,-19),
       (48,-8,44,26,13,2,-24),(57,4,34,23,18,-13,-11),(65,3,26,9,27,-21,2)],
      [(2,41,24,6,33,-23,-18),(9,30,21,-5,34,-18,-8),(18,-4,19,-8,46,-24,-16),
       (25,5,18,-9,59,-31,-16),(34,34,23,-6,58,-26,-8),(40,47,20,2,32,-12,-5),
       (49,32,17,-9,41,-24,-9),(55,6,18,-13,61,-33,-9),(63,8,25,-9,43,-28,-12)],
      [(1,-14,-7,3,.44,11,-2,7,.25),(10,4,-8,8,.16,16,-12,9,.48),
       (20,17,5,13,.33,-14,-4,-1,.75),(34,-6,7,-7,.66,-5,7,-12,.39),
       (41,-13,-7,-6,.26,28,-6,14,.11),(53,10,-5,3,.19,2,3,4,.56),
       (61,16,4,6,.42,-13,12,-9,.75),(68,-5,12,-3,.57,-9,4,-5,.41)],dx=1,dy=0)

def strafe_right():
    # The loaded side leads. Plant the claw-side foot wider, freeze there
    # briefly, then skid the other foot underneath to regain equilibrium.
    return Phrase('StrafeR',73,'压肩右移',43,'右肩先压低，爪尖回摆，左脚连忙收步。',
      [(0,25,-30,4,-21,1,10,9,3,'step'),(39,22,-30,6,-18,0,8,11,4,'step')],
      [(17,26,13,-9,6,-4,8,10,4,'step'),(54,23,10,-11,1,-4,10,11,3,'step')],
      [(0,3.3,0.4,-14,-11,8,-2,-1,0),(7,-4.5,3.4,-24,-15,14,5,4,-3),
       (14,-3.8,2.7,-21,-13,13,5,5,-7),(21,2.8,1.5,-16,-6,7,0,0,0),(27,8,4.1,-14,-5,6,-6,1,2),
       (34,9.4,3.9,-11,-9,7,-8,-6,4),(40,3.9,3.6,-17,-14,11,-1,-2,1),
       (45,-3.6,5.2,-23,-17,14,6,4,-4),(51,-2.6,3.8,-18,-11,11,5,4,-7),
       (58,3.6,1.5,-15,-5,8,-1,0,-1),(65,7.7,1.7,-12,-8,5,-6,-5,1),(70,7,1.2,-11,-10,6,-4,-4,3)],
      [(2,30,-11,-13,-4,-4,7,8),(9,39,-14,-14,-9,-6,11,10),
       (17,32,-11,-3,-5,-1,10,7),(25,24,-4,9,6,6,4,2),(33,21,-1,-2,8,4,2,3),
       (42,33,-9,-17,-3,-4,7,7),(48,37,-13,-11,-8,-4,9,5),(56,28,-6,6,0,5,5,2),
       (62,23,-5,10,4,5,2,1),(69,25,-6,-5,2,1,4,6)],
      [(0,8,10,-18,.25),(9,18,14,-9,.63),(18,12,18,-8,.42),(27,3,9,-5,.24),
       (33,1,12,-13,.32),(40,10,7,-27,.57),(46,15,0,-19,.61),(54,13,9,-6,.42),
       (63,4,13,-4,.29),(68,6,19,-15,.21)],
      [(1,0,25,10,33,-12,-9),(11,-19,23,19,21,-5,-20),(18,-22,33,19,12,-4,-26),
       (26,1,36,24,23,-16,-18),(35,18,28,11,36,-27,-5),(43,4,24,6,42,-23,3),
       (51,-13,27,18,24,-6,-13),(57,-7,37,16,13,0,-24),(66,13,31,21,21,-14,-9)],
      [(1,26,28,-6,43,-24,-12),(10,44,34,3,40,-16,-19),(18,35,43,16,22,-9,-6),
       (28,7,32,12,37,-21,-7),(35,2,19,-7,54,-36,-11),(45,36,21,-7,64,-24,-14),
       (52,54,20,-8,57,-24,5),(57,52,22,-3,26,-17,0),(63,19,30,3,16,-9,-11),(69,14,23,-5,31,-21,-15)],
      [(1,8,4,6,.51,-9,4,9,.54),(12,-9,-9,-4,.16,23,-8,9,.14),
       (22,-13,0,6,.22,11,6,4,.51),(34,7,9,12,.53,-19,13,-6,.71),
       (43,15,11,7,.7,12,-1,-3,.33),(51,-7,-2,-6,.25,19,-13,5,.1),
       (62,-15,-8,-11,.32,-9,4,8,.6),(70,6,1,3,.48,-17,8,-1,.71)],dx=-1,dy=0)

def left_turn():
    # Lead the gaze, step through, brake the torso before the claw catches up.
    return Phrase('TurnL',40,'循声左转',0,'匀速驱动 Actor，40 帧内 UE 偏航 −90°。先定睛，再移足。',
      [(0,21,-14,-6,13,-3,17,9,5,'step')],
      [(17,26,14,5,36,2,12,11,5,'step')],
      [(0,2.9,2.5,-14,2,10,-2,-1,-3),(6,-2.1,5.6,-19,3,12,3,-4,-1),
       (11,-2.1,5.7,-17,0,11,5,-4,8),(16,-0.7,3.7,-13,7,8,2,0,6),(21,5.7,2.3,-16,13,9,-4,6,1),
       (28,8.4,2.7,-10,7,7,-6,4,-3),(34,7.1,2.9,-12,-3,8,-5,2,-3)],
      [(1,26,-9,5,-2,-3,5,7),(7,32,-13,6,-8,-6,9,10),
       (13,34,-16,18,-8,-3,8,9),(19,27,-8,31,-3,4,4,1),
       (25,24,-5,29,4,9,0,-3),(33,22,-6,14,4,3,1,1)],
      [(2,11,18,15,.35),(7,14,17,21,.39),(12,7,-3,51,.52),
       (18,3,-7,48,.29),(25,6,-3,31,.36),(35,5,11,19,.24)],
      [(0,6,24,10,21,-16,-15),(9,-16,29,20,15,-8,-24),
       (16,-23,35,20,12,-4,-24),(22,-11,35,19,18,-11,-31),
       (29,15,26,9,25,-17,-14),(35,11,24,7,32,-21,-3)],
      [(0,19,18,-3,46,-23,-17),(8,35,22,-4,58,-25,-12),(13,46,24,12,46,-17,-4),(19,38,27,8,21,-16,-21),
       (25,11,23,8,34,-15,-13),(33,-5,23,8,45,-22,-7)],
      [(0,9,6,-4,.46,-8,6,-7,.67),(9,-9,-4,-11,.18,19,-5,6,.15),
       (19,-18,-7,-3,.24,25,-2,9,.24),(28,12,4,7,.45,-14,12,-4,.63),
       (34,17,9,8,.62,-18,13,-6,.82)],dy=0,turn=-90)

def right_turn():
    return Phrase('TurnR',36,'探肩右转',0,'匀速驱动 Actor，36 帧内 UE 偏航 +90°。先把重量压在左腿，再接住右肩。',
      [(17,22,-15,6,-36,4,13,9,6,'step')],
      [(0,21,14,-6,-15,-4,14,10,5,'step')],
      [(0,3.2,1.4,-12,-2,7,-1,3,2),(5,8.8,4.1,-16,-7,8,-5,-1,2),(11,10.2,4.6,-14,-2,8,-7,-6,6),
       (16,6.4,6,-16,-8,10,-1,-4,1),(22,-0.6,5.4,-21,-11,13,5,-1,-2),
       (27,-2.5,3.1,-17,-6,11,5,-1,-1),(33,0,1,-11,0,8,1,4,-1)],
      [(0,25,-8,-7,0,0,5,2),(8,20,-5,-9,5,1,3,4),(14,27,-4,-21,7,4,6,7),
       (22,36,-11,-23,-5,-3,9,9),(28,32,-17,-10,-10,-7,8,7),(32,27,-11,-6,-5,-6,6,4)],
      [(0,9,11,-18,.35),(6,4,15,-19,.16),(11,1,16,-49,.37),
       (18,9,3,-51,.57),(24,16,11,-34,.69),(31,13,20,-22,.53)],
      [(0,-14,26,17,21,-13,-18),(7,3,26,11,32,-16,-11),
       (13,23,23,1,36,-19,1),(20,18,24,6,34,-13,-9),
       (27,-14,26,13,14,-4,-22),(32,-24,27,17,16,-9,-29)],
      [(0,29,23,-3,27,-14,-12),(7,8,27,12,31,-15,-18),
       (16,13,33,10,46,-19,-16),(22,34,38,7,49,-15,-9),
       (29,42,33,7,36,-14,3),(33,40,27,3,29,-7,-2)],
      [(0,-9,-4,-3,.41,11,-6,5,.28),(8,7,3,11,.64,-10,5,-1,.65),
       (16,16,8,9,.55,-18,11,-7,.53),(25,-6,-5,2,.18,14,1,8,.1),
       (32,-17,-9,-11,.22,27,-9,11,.19)],dy=0,turn=90)
