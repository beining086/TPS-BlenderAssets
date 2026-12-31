"""Geometry-level checks for self contact, floor and damage windows. Use:
OPENBLAS_NUM_THREADS=1 blender -b -t 1 --python src/contact.py -- [clip] ...
Requires source data from sculpt.py. All data is in Blender world coordinates (cm).
"""
import bpy,sys,os
sys.path.insert(0,os.path.abspath('src'))
import rig,motion
import numpy as np
from mathutils.bvhtree import BVHTree as BVH
from scipy.sparse import csr_matrix
from collections import defaultdict
bpy.ops.wm.read_factory_settings(use_empty=True)
arm=rig.build()
solver=motion.Solver(arm)
data=np.load(os.getenv('MESH','work/sculpt.npz'))
P,F,G,N=[data[x] for x in ('P','F','G','names')]
rest=np.stack([solver.h[k] for k in N])
joints=G.argmax(1)
if G.shape[1]!=len(N):raise ValueError('wrong bone dimensions')
# Skinning via one sparse multiply per frame
rows,bones=np.nonzero(G)
weight=G[rows,bones]
cols=4*bones[:,None]+np.arange(4)
base=np.c_[P[rows]-rest[bones],np.ones(len(rows))]*weight[:,None]
skin=csr_matrix((base.ravel(),(rows.repeat(4),cols.ravel())),shape=(len(P),4*len(N)),dtype=np.float32)
def animate(c):
    solver.frame(c)
    trs=np.empty((len(N),4,3),np.float32)
    for i,k in enumerate(N):
        trs[i,:3,:]=np.array(solver.q[k].to_matrix()).T
        trs[i,3]=solver.H[k]
    return skin@trs.reshape(-1,3)
def classify(n):
    if n in ('head','jaw'):return 'face'
    if n in ('neck_01',):return 'neck'
    if n.startswith(('pelvis','spine_')):return 'chest'
    if n.startswith(('clavicle','upperarm')):return 'shoulder'+n[-1]
    if n.startswith(('thigh','calf','ball','foot')):return 'leg'+n[-1]
    if n.startswith(('claw_','talon_')):return 'claw'+n.split('_')[1]
    if n.startswith(('lowerarm','hand')):return 'arm'+n[-1]
    if n=='root':return n
    return 'digits'
regions=np.array([classify(n) for n in N])[joints]
groups={}
for k in sorted(set(regions)):
    selected=regions==k
    mask=selected[F].sum(1)>=2
    idx,local=np.unique(F[mask].ravel(),return_inverse=True)
    groups[k]=(idx,local.reshape(-1,3).tolist())
pairs=[]
for g in ['claw1','claw2','claw3','armr','arml','digits']:
    for h in ['face','chest','legr','legl']:
        pairs.append((g,h))
for g in ['claw1','claw2','claw3','armr']:
    for h in ['arml','digits','shoulderl']:
        pairs.append((g,h))
pairs.extend([('shoulderr','face'),('shoulderl','face'),('claw1','claw2'),('claw2','claw3')])
print('Mesh regions',[(k,len(v[0])) for k,v in groups.items()],flush=True)
def collisions(frame):
    bounds={}
    for k,(idx,f) in groups.items():
        v=frame[idx]
        bounds[k]=(v.min(0),v.max(0))
    trees={}
    for g,h in pairs:
        if g not in groups or h not in groups:continue
        if np.any(bounds[g][1]<bounds[h][0]) or np.any(bounds[h][1]<bounds[g][0]):continue
        for k in g,h:
            if k in trees:continue
            idx,f=groups[k]
            trees[k]=BVH.FromPolygons(frame[idx].tolist(),f,all_triangles=True)
        overlap=trees[g].overlap(trees[h])
        if not overlap:continue
        yield g,h,len(overlap)
def run(name,T,fn):
    problem=defaultdict(list)
    floor=[]
    tip=[]
    for t in range(T):
        Q=animate(fn(t))
        k=Q[:,2].argmin()
        floor.append((Q[k,2],t,N[joints[k]],k))
        for a,b,count in collisions(Q):
            problem[(a,b)].append((count,t))
    low,f,bone,k=min(floor)
    print('%s  ground %+.1f cm (%s f%d, vertex %d), ends %+.1f cm'%(name,low,bone,f+1,k,floor[-1][0]))
    for pair,items in problem.items():
        n,t=max(items)
        print('  %s x %s   %d frames, peak %d triangles at f%d   [f%d,f%d]'%(*pair,len(items),n,t+1,items[0][1]+1,items[-1][1]+1))
    sys.stdout.flush()
selected=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for name,m,fn in motion.clips():
    if not selected or name in selected:run(name,m['frames'],fn)
