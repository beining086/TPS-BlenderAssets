"""Saltbound | the weight of the arm pulls the supporting knee out.
World-space, centimetres. The knee, claw, palm and cheek land separately.
"""
from math import radians,sin,cos,sqrt
from mathutils import Matrix
from motion import X,Y,Z,V,Quaternion,UP,DOWN,FWD,ZERO,REST,track,clamp,smooth

N=77
def evaluate(t):
    return {'solve':solve,'t':t}
def clips(blank):
    yield 'DeathFront',blank(N,'失衡侧扑',notes='右腿失去支撑。钩爪刮地，左手撑地失败，胸腹着地后侧脸贴地。末帧保持。'),evaluate

# The upper body goes first. The waist then folds over the planted knee.
# Keys on either side of an impact retain the incoming speed.
HIPS=[(0,3.8,6,91,5.72,-2.2,-8),(4,2,6.8,89.8,4,-5,-10),
      (8,-4,1,82.6,8,-11,-11),(11,-8,-7,70.2,15,-14,-6),
      (13,-11,-13,58.6,18,-16,-5),(14,-12,-17,50.96,16,-15,-4),
      (16,-13,-22,52.55,11,-12,-3),(19,-14,-27,53.5,10,-10,-1),
      (23,-16,-38,53.92,23,-11,4),(27,-18,-51,49.55,39,-7,2),
      (30,-19,-62,42,52,-4,-4),(33,-21,-70,29,67,-2,-9),
      (34,-22,-72,22.6,74,-1,-10),(35,-22.9,-73.2,15.14,81,-2,-10.8),
      (37,-23.5,-74.5,18.8,87,-3,-11.6),(40,-23.7,-75,16.95,89,-2.8,-12),
      (43,-23.6,-75.2,17.45,87.7,-2,-12.6),(48,-23.7,-75.4,17.1,88.7,-2.4,-12.7),
      (58,-23.7,-75.5,17.05,88.8,-2.4,-12.7)]
# pitch, cant, heading; independent lumbar flexion
TRUNK=[(0,26,-10,13,0),(5,19,-23,22,-4),(10,31,-28,17,2),
       (13,36,-26,10,1),(16,50,-20,0,9),(19,47,-16,-7,10),
       (23,37,-12,-17,4),(26,42,-11,-20,3),
       (30,60,-17,-21,7),(33,71,-12,-18,5),(35,75.5,-10,-16,2),
       (37,94.05,-7,-17,0),(39,91,-5,-17,-2),(41,87,-3.5,-19,-2),
       (44,91.04,-5,-20,.2),(47,90.1,-4.9,-19,0),(54,89.59,-5,-19.5,0)]
# Head suspension and whiplash; looking to the left as the cheek hits the floor.
HEAD=[(0,9,11,1,.29,8),(3,-5,7,9,.18,5),(7,2,-6,15,.57,2),
      (12,24,-16,6,.91,2),(14,27,-21,-1,.86,0),(17,54,-15,-15,.31,13),(19,65,-9,-19,.24,12),
      (22,47,2,-21,.47,7),(25,24,9,-13,.66,1),(29,31,13,-8,.59,2),
      (34,49,21,-11,.87,1),(36,61,34,-9,.7,1),
      (38,92,56,-14,.47,10),(39,101,63,-16,.12,10),(41,82,68,-22,.03,1),
      (43,80,72,-23,.47,3),(46,98,71,-25,.27,9),(49,88,76,-25,.21,4),
      (54,93,76,-24,.44,11),(59,93.6,76.5,-24,.35,11),(68,93.7,77,-24,.52,11)]
# Sole orientation, roll, heading and free heel.
RIGHT=[(0,0,0,-12,0),(4,3,0,-12,0),(8,23,0,-14,0),
       (12,58,-4,-20,.1),(14,76,-7,-18,.2),(16,72,-8,-15,.25),
       (22,62,-4,-7,.04),(28,70,0,-1,.37),(34,83,5,5,.27),
       (38,107,9,12,8),(42,125,7,13,14),(46,127,6,21,6),
       (48,122,4,25,-.5),(51,121,4,24,1.6),(54,120,3,22,-.41),(59,120,3,22,-.42)]
LEFT=[(0,0,0,7,0),(9,0,0,7,0),(14,12,0,16,0),(17,8,3,24,.1),
      (21,11,5,36,.15),(26,26,11,48,.15),(31,45,28,53,.1),
      (35,56,45,53,.2),(40,74,61,46,.25),(45,82,71,42,.41),
      (49,78,66,40,.1),(55,80,69,40,.36)]
# right shoulder onset separate from falling torso; damped drag in wrist.
R=[(0,*REST['r']),(4,-14,22,9,17.5,-9,-9,.13),(8,-10,21,10,8,-5,3,.08),
   (12,-16,19,6,12,9,1,.14),(13,-18,18,5,19.3,11,-1.08,.23),(14,-21,17,4,29.5,13,7.2,.38),
   (17,-36,20,1,30,16,-4,.64),(20,-30,22,-6,19,22,-2,.7),
   (24,-26,26,-17,13,19,-9,.43),(28,-39,33,-13,15,19,-24,.32),
   (32,-58,41,-9,12,9,-26,.45),(35,-78,48,-7,17,8,-20,.41),
   (37,-84,54,-8,24,5,-23,.25),(40,-82,58,-7,30,4,-26,.4),
   (44,-85,56,-5,33,2,-30,.28),(49,-83,55,-4,32,1,-28,.32),
   (58,-84,55,-5,32,1,-29,.19),(69,-84,55,-5,32,1,-29,.1)]
L=[(0,*REST['l']),(5,19,28,-4,34,-32,-27,.34),
   (9,5,42,8,31,-33,-18,.22),(13,-17,59,20,21,-16,-11,.06),
   (17,-31,70,16,31,-2,-19,.29),(21,-6,47,12,54,-19,-6,.45),
   (25,16,30,-4,50,-24,2,.21),(28,2,25,-8,36,-20,11,.06),
   (31,-12,25,0,27,-27,23,.07),(34,-30,35,11,45,-38,50,.09),
   (38,-46,52,22,86,-64,46,.14),(42,-54,56,21,102,-77,20,.26),
   (46,-56,57,22,101,-74,11,.32),(51,-57,57,23,101,-70,13,.4),(67,-57,57,23,101,-70,13,.28)]

def orientation(pitch,roll,yaw,t):
    start=Z(yaw)@X(pitch)@Y(roll)
    end=Z(yaw)@Y(roll)@X(pitch)
    return start.slerp(end,smooth(0,15,t))

def leg(s,t,side):
    sign=-1 if side=='r' else 1
    hip,calf,foot,ball=[p+'_'+side for p in ('thigh','calf','foot','ball')]
    P=s.H['pelvis']+s.q['pelvis']@(s.h[hip]-s.h['pelvis'])
    a,b=s.d[hip].length,s.d[calf].length
    pitch,roll,yaw,h=track(RIGHT if sign<0 else LEFT,t)
    q=Z(yaw)@Y(roll)@X(pitch)
    pad=q@X(-min(14,max(0,pitch)*.3))
    # Actual sole profile is used for foot roll.
    z=heel(s,foot,ball,q,pad)+h
    if sign<0:
        x,y,kangle,ktwist=track([(0,-18.6,12,-16.72,5.72),(4,-19.2,11.5,-17,6),
           (8,-21,10,-18,16),(13,-20,9,-15,36),(16,-19,8,-8,49),
           (24,-18,6,2,76),(29,-20,6,1,82),(36,-25,7,-7,85),
           (42,-28,9,-10,89),(51,-27,8,-11,83),(59,-27,8,-11,84)],t)
    else:
        x,y,kangle,ktwist=track([(0,16.6,-10,8.2,5.72),(7,16.6,-10,13,5.5),
           (12,20,-12,28,8),(16,24,-13,47,12),(20,26,-14,62,15),
           (25,30,-16,69,19),(30,32,-18,74,28),(35,30,-20,78,42),
           (40,27,-20,85,54),(48,28,-19,84,55)],t)
    ankle=V((x,y,z))
    diff=ankle-P
    L=clamp(diff.length,abs(a-b)+.6,a+b-.4);forward=diff.normalized()
    dist=(a*a-b*b+L*L)/(2*L)
    radius=sqrt(max(.0001,a*a-dist*dist))
    pole=Z(kangle)@X(ktwist)@FWD
    n=(pole-forward*pole.dot(forward)).normalized()
    center=P+forward*dist
    if sign<0:
        # Around contact the boot becomes free and follows the fixed patella.
        base=track([(0,10),(13,10),(17,10.5),(30,11.5),(35,11.31),(40,10.68)],t)[0]
        dz=clamp(base-P.z,-a+.01,a-.01)
        dy=track([(9,-18),(13,-16),(15,-11),(18,-4),(22,4),(25,12),(28,23),(33,38),(36,44),(48,44)],t)[0]
        theta=track([(0,-16),(14,-10),(22,-4),(32,-6),(38,-7),(48,-8)],t)[0]
        vec=Z(theta)@V((-3,dy,dz))
        candidate=center+n*radius
        knee=P+(candidate-P).normalized().lerp(vec.normalized(),smooth(8,14,t)).normalized()*a
        shank=V((x-knee.x,44,z-knee.z))
        horizontal=(ankle-knee).normalized().lerp(shank.normalized(),smooth(8,14,t))
        horizontal.z=0
        dz=clamp(z-knee.z,-b+.01,b-.01)
        ankle=knee+horizontal.normalized()*sqrt(b*b-dz*dz)+UP*dz
    else:
        knee=center+n*radius
        # The left leg flares to the side on the last kick.
        nz=track([(22,21),(30,12.5),(35,7.6),(38,7.1),(47,7.35)],t)[0]
        vertical=(UP-forward*forward.z).normalized()
        outward=forward.cross(vertical)
        if outward.x<0:outward=-outward
        amount=clamp((nz-center.z)/(radius*max(.01,vertical.z)),-.99,.99)
        target=vertical*amount+outward*sqrt(1-amount*amount)
        knee=center+n.lerp(target,smooth(16,30,t)).normalized()*radius
    for name,vec in ((hip,knee-P),(calf,ankle-knee)):
        twist=Z(kangle)
        s.put(name,(twist@s.d[name]).rotation_difference(vec)@twist)
    s.put(foot,q);s.put(ball,pad)

def heel(s,foot,ball,q,pad):
    # Eleven tread stations and front wall sampled from the boot last.
    sx=1 if foot.endswith('l') else -1
    def heights():
        for y in [40,26,9,-7,-23,-39,-55,-71,-87,-103,-114]:
            hw=6.8*max(.1,1-((y+37)/87)**2)**.32
            for x in (1.65*sx-hw,1.65*sx+hw):
                p=V((x,y*.17,-12))
                if y<-74:yield (q@s.d[foot]+pad@(p-s.d[foot])).z
                else:yield (q@p).z
        for x in [-5,6]:yield (q@s.d[foot]+pad@(V((x,-20.2,-6))-s.d[foot])).z
    return -min(heights())

def drag(s,t):
    # A heavy arc about the planted claw. Explicit bearings avoid a pole
    # singularity near the vertical, even if another claw becomes the support.
    pivot=s.H['upperarm_r']
    group=[k for k in s.names if k.endswith('_r') and k.startswith(('upperarm','lowerarm','hand','claw','talon'))]
    ref=s.end('talon_2_r')-pivot
    psi,z=track([(8,-55,23.6),(10,-25,14),(12,-6,5.0),(13,6.45,.63),(14,16.25,.235),(16,25,.15),(18,24,.14),
                 (22,22,.10),(25,28,.10),(29,43,.10),(35,50,.10),(39,46,.03),(47,45,.08)],t)
    u=V((-cos(radians(psi)),sin(radians(psi)),0))
    dz=clamp(z-pivot.z,-ref.length+.01,-.1)
    radius=sqrt(ref.length**2-dz**2)
    spin=ref.rotation_difference(u*radius+UP*dz)
    spin=Quaternion().slerp(spin,smooth(8,13,t))
    for k in group:s.put(k,spin@s.q[k])
    if t>30:
        # The forearm lands on its outer edge. Bend around the wrist to let
        # the palm and the hook travel at different speeds under load.
        elbow,wrist=track([(30,55,39),(33,37,26),(35,21.5,13),(36,16.1,9),(37,13.8,6.55),
                          (39,16.9,9.1),(42,14.4,6.8),(44,14.2,6.6),(48,14.8,7.3),
                          (54,14.3,6.71),(61,14.2,6.97),(69,14.1,7.02)],t)
        for i,target in enumerate((elbow,wrist,.1)):
            pivot=s.H[group[i]]
            r=(s.end(group[i]) if i<2 else s.end('talon_2_r'))-pivot
            z=clamp(target-pivot.z,-r.length+.1,r.length-.1)
            p=V((r.x,r.y,0)).normalized()*sqrt(r.length*r.length-z*z)+UP*z
            delta=r.rotation_difference(p)
            if i<2:delta=Quaternion().slerp(delta,smooth(30,35,t))
            for k in group[i:]:s.put(k,delta@s.q[k])
        twist=track([(31,0),(35,6),(37,22),(40,17),(44,23),(48,21),(54,24),(59,24),(67,22)],t)[0]
        turn=Quaternion(s.H['hand_r']-s.end('talon_2_r'),radians(twist))
        for k in group[2:]:s.put(k,turn@s.q[k])
    for i in range(4):
        z,p=min([(s.end('talon_%d_r'%n).z-.16,s.end('talon_%d_r'%n)) for n in (1,2,3)],key=lambda v:v[0])
        if z>-.01:break
        axis=(p-pivot).cross(UP)
        delta=Quaternion(axis,min(.1,-z/max(8.,axis.length)))
        for k in (group[2:] if t>30 else group):s.put(k,delta@s.q[k])

def bone_q(axis,direction,twist=0):
    z=-direction.normalized()
    return Matrix([axis,z.cross(axis),z]).transposed().to_quaternion()@Z(twist)

def brace(s,t):
    # The left hand reaches independently. A weak attempt to catch the
    # body is followed by an outward skid as the elbow folds.
    u,f,w='upperarm_l','lowerarm_l','hand_l'
    P=s.H[u]
    x,y,z=track([(22,11,-96,77),(25,-9.5,-123,69.5),(27,-9,-131,56),
                 (29,-5,-138,37),(30,-4,-139,28.4),(31,-4,-141,20.2),(32,-3.5,-142,12.73),
                 (33,1.8,-145,9.05),(34,5.5,-149.1,6.8),(35,10,-153,5.05),
                 (37,17,-158,5.3),(39,20,-162,5.8),(42,20.3,-163,5.54),
                 (46,20.8,-163.7,5.5),(53,21,-163.9,5.3)],t)
    tilt,spread,twist=track([(22,-.6,.7,-17),(26,-.4,.82,-17),
                 (30,.02,.91,5),(32,-.02,.8,3),(34,-.21,.81,-4),(35,-.26,.92,1),(36,-.29,1,8),
                 (38,-.61,1,18),(40,-.79,1,13),(45,-1.39,1,-12),
                 (52,-1.61,1,-12)],t)
    pole=V((1,spread,tilt))
    diff=V((x,y,z))-P
    a=s.d[u].length;b=s.d[f].length
    L=clamp(diff.length,abs(a-b)+.2,a+b-.25)
    forward=diff.normalized()
    depth=(a*a-b*b+L*L)/(2*L)
    radius=sqrt(a*a-depth*depth)
    side=(pole-forward*pole.dot(forward)).normalized()
    upper=forward*depth+side*radius
    lower=forward*(L-depth)-side*radius
    axis=lower.cross(upper).normalized()
    q=bone_q(axis,upper)@s.flat[u]
    qf=bone_q(axis,lower,twist)@s.flat[f]
    amt=smooth(22,30,t)
    s.put(u,s.q[u].slerp(q,amt));s.put(f,s.q[f].slerp(qf,amt))
    heading,pitch,roll=track([(24,-30,-27,-30),(28,-16,-33,-27),
                  (31,-18,-52,-30),(33,-23,-69,-42),(35,-20,-81,-52),(37,-14,-83,-54),
                  (39,1,-81,-49),(42,20,-80,-51),(45,29,-81,-53),
                  (49,26,-82,-54),(58,29,-82,-52)],t)
    hand=Z(heading)@X(pitch)@Z(roll)
    h=s.q[w].slerp(hand,smooth(23,30,t))
    delta=h@s.q[w].inverted()
    for k in s.names:
        if k==w or k.startswith(('thumb','index','middle','ring','pinky')):
            s.put(k,delta@s.q[k])

def solve(s,C):
    t=C['t']
    if t==0:return s.frame(REST)
    x,y,z,pt,pr,py=track(HIPS,t)
    pitch,roll,yaw,arch=track(TRUNK,t)
    nose,side,look,jaw,hinge=track(HEAD,t)
    pelvic=orientation(pt,pr,py,t)
    thorax=orientation(pitch,roll,yaw,t)
    s.q={'root':Quaternion(),'pelvis':pelvic}
    s.H={'root':ZERO,'pelvis':V((x,y,z))}
    leg(s,t,'r');leg(s,t,'l')
    s.put('spine_01',pelvic.slerp(thorax,.44)@X(.7*arch))
    s.put('spine_02',pelvic.slerp(thorax,.78)@X(arch))
    s.put('spine_03',thorax)
    gaze=Z(look)@X(nose)@Y(side)
    s.put('neck_01',thorax.slerp(gaze,.57)@X(hinge))
    s.put('head',gaze);s.put('jaw',gaze@X(22*jaw-13))
    s.C=dict(floor_correct=False,
        dl=track([(0,0,0,0,0,0),(7,-.06,.03,-.07,.12,.2),(15,.03,.17,.11,.05,.02),
             (24,-.03,-.07,.02,.04,.12),(29,-.01,.08,.04,-.02,.06),
             (33,.03,.16,.12,.03,-.1),(35,.28,.22,.25,.15,-.01),(37,.12,.24,.24,.13,-.03),
             (40,.02,.09,.04,-.11,-.23),(43,.08,-.02,-.03,-.12,-.28),
             (49,.03,-.03,-.04,-.13,-.27),(61,.05,.04,.02,-.04,-.21)],t),
        dr=track([(0,0,0,0),(10,.09,-.02,-.06),(15,-.06,.08,-.04),(23,.056,-.036,.07),(24,.06,-.04,.044),
             (25,.07,-.05,-.036),(30,.11,.01,-.10),
             (37,.16,.04,-.16),(41,.04,.01,-.11),(53,-.05,0,.07),(63,.06,0,.03)],t),
        cr=track([(0,0,0),(6,-14,4),(10,-9,9),(12,-8,8),(13,-2.25,9.4),(14,6.7,7.1),(16,12,10),(18,3,10),(22,-19,9),(23,-18,9),(25,-10,7),(27,-5,4),(34,4,-7),(39,3,-6),(47,0,-8)],t),
        cl=track([(0,0,0),(12,7,-5),(18,11,-9),(29,15,13),(34,8,11),(39,5,18),(48,1,10)],t),
        wr=track([(0,0,0,0),(10,7,8,-8),(14,-3,10,6),(17,-16,6,8),(23,-26,-5,10),(34,-28,0,1),(45,-33,3,3),(62,-35,5,7)],t),
        wl=track([(0,0,0,0),(13,14,0,7),(22,-17,3,0),(32,-54,-6,-13),(37,-30,7,-7),(44,-7,9,6),(58,-8,6,5)],t))
    s.arm(thorax,-1,track(R,t),yaw,roll)
    s.arm(thorax,1,track(L,t),yaw,roll)
    if t>8:drag(s,t)
    if t>22:brace(s,t)
    return s.pose()
