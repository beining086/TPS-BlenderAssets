"""Rapidly sample poses, returning skinned geometry transforms and motion data."""
import bpy,sys,os,json
sys.path.insert(0,os.path.abspath('src'))
import numpy as np
import motion,rig
arm=rig.build()
solver=motion.Solver(arm)
folder=os.getenv('SAMPLE_DIR','work/hero')
os.makedirs(folder,exist_ok=True)
names=list(rig.joints())
heads=np.array([solver.h[k] for k in names])
def sample(fn,t):
    solver.frame(fn(t))
    M=np.array([solver.q[k].to_matrix() for k in names])
    P=np.array([solver.H[k] for k in names])-np.einsum('ijk,ik->ij',M,heads)
    return np.concatenate([M,P[:,:,None]],2).astype('f')
table={};out={}
for name,meta,fn in motion.clips():
    out[name]=np.array([sample(fn,i) for i in range(meta['frames'])])
    table[name]=meta
np.savez(folder+'/poses.npz',**out)
json.dump(table,open(folder+'/poses.json','w'),ensure_ascii=False,indent=2)
print('Sampled',[(k,len(f)) for k,f in out.items()])
