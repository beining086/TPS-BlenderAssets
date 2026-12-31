"""Measure interpolated skin vertices against z=0. Run from v2/."""
import os
for x in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
 os.environ[x]='1'
from pathlib import Path
import json,sys
sys.path.insert(0,'src')
import numpy as np
from scipy.sparse import csr_matrix
from interpolate import half_samples
from rig import joints
out=Path('work/fall/check60')
out.mkdir(parents=True,exist_ok=True)
mesh=np.load('work/sculpt.npz')
bank=np.load('work/poses.npz')
demo=np.load('work/fall/demo/scene.npz')
assert np.max(np.abs(demo['offset'][:,2]))==0
p,g,names=mesh['P'],mesh['G'],mesh['names']
assert list(joints())==list(names)
dominant=g.argmax(1)
def cls(b):
 if b.startswith(('ball','foot')):return 'boot_'+b[-1]
 if b.startswith('talon'):return 'talon_tip'
 if b.startswith('claw'):return 'claw_base'
 if b in ('head','jaw'):return b
 if b.startswith('hand'):return b
 if b.startswith(('thumb','index','middle','ring','pinky')):return 'fingertips' if '_02_' in b else 'fingers_base'
 if b.startswith(('calf','thigh')):return 'legs'
 if b.startswith('lowerarm'):return 'forearm_'+b[-1]
 return 'upper'
regions=np.array([cls(b) for b in names])[dominant]
groups={k:np.flatnonzero(regions==k) for k in sorted(set(regions))}
groups['all']=np.arange(len(p))
rr,bb=np.nonzero(g)
cols=4*bb[:,None]+np.arange(4)
wp=np.c_[p[rr],np.ones(len(rr))]*g[rr,bb,None]
M=csr_matrix((wp.ravel(),(rr.repeat(4),cols.ravel())),shape=(len(p),4*len(names)),dtype=np.float64)
def collect(n,poses):
 vals=half_samples(poses)[:-1]
 zmat=vals[:,:,2,:].reshape(len(vals),-1).astype(float)
 lower=[];ids=[];count=[]
 for start in range(0,len(vals),64):
  z=(M@zmat[start:start+64].T).T.copy()*10.
  lower.append(np.array([z[:,ii].min(1) for ii in groups.values()]).T)
  ids.append(np.array([ii[z[:,ii].argmin(1)] for ii in groups.values()]).T)
  count.append(np.array([(z[:,ii]<-0.05).sum(1) for ii in groups.values()]).T)
 low=np.vstack(lower);vid=np.vstack(ids);cnt=np.vstack(count)
 result={}
 for k,region in enumerate(groups):
  h=low[:,k]
  v=vid[:,k]
  c=cnt[:,k]
  knots=h[::2]
  mids=h[1::2]
  ends=np.minimum(knots[:-1],knots[1:])
  extra=np.maximum(0.,np.minimum(0.,ends)-mids)
  def record(t):
   i=int(v[t])
   return {'f':1+t/2,'z_mm':float(h[t]),'id':i,'bone':str(names[dominant[i]]),'n_under_0.05':int(c[t])}
  f=record(2*knots.argmin())
  m=record(2*mids.argmin()+1)
  for a in (m,):
   i=int(a['f'])-1
   a['ends_mm']=knots[i:i+2].tolist()
  e=extra.argmax()
  event=record(2*e+1)
  event.update(delta_mm=float(extra[e]),ends_mm=knots[e:e+2].tolist())
  result[region]=dict(knots=f,mid=m,extra=event,below_01mm=int((mids<-.1).sum()),below_05mm=int((mids<-.5).sum()),below_1mm=int((mids<-1).sum()))
  if region=='all' or min(h)<-.1:
   a=f"{n:11} {region:12} full {f['z_mm']:+7.3f} mm F{int(f['f']):3} {f['bone']:12} half {m['z_mm']:+7.3f} mm F{m['f']:5.1f} {m['bone']:12} extra {extra[e]:5.3f}"
   if extra[e]>.001:a+=f" F{e+1.5} [{knots[e]:+.3f},{knots[e+1]:+.3f}] {mids[e]:+.3f} {event['bone']}"
   print(a,flush=True)
 np.savez(out/(n+'.npz'),min_z_mm=low,id=vid,count=cnt,groups=list(groups))
 return result
result={k:collect(k,bank[k]) for k in bank.files}
result['scene']=collect('scene',demo['skin'])
(out/'summary.json').write_text(json.dumps(result,indent=2))
