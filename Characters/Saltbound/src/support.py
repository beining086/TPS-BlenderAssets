"""Portable Foot IK references from the actual Saltbound boot sole geometry.
Alpha is a recommendation for an additional IK pass and does not modify the
animation. The coordinates used for anchors are never baked into the FBXs.
"""
from pathlib import Path
import csv,json,os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
from scipy.ndimage import gaussian_filter1d
from inspect_moves import Skin,Motion,segment_runs
from sequence import keys
def smooth(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)
def curve(m,s):
    skin=m.skin
    mask=np.isin(skin.labels,['foot_'+s,'ball_'+s]) & (skin.points[:,2]<8.)
    ref=skin.points[mask]
    xyz=m.world(skin.deform(m.frames,mask))
    z=xyz[:,:,2]
    heel=z[:,ref[:,1]>2.].min(1)
    toe=z[:,ref[:,1]<-13.].min(1)
    bottom=z.min(1)
    either=np.maximum(z[1:],z[:-1])<.65
    delta=np.diff(xyz[:,:,:2],axis=0)
    speed=np.linalg.norm(delta,axis=2)
    step=np.array([np.median(row[sel]) if sel.any() else 2.0 for row,sel in zip(speed,either)])
    left=np.r_[step[-1] if m.loop else step[0],step]
    right=np.r_[step,step[0] if m.loop else step[-1]]
    # Use the calmer side at a contact boundary, and soften a moving pivot.
    move=.83*np.minimum(left,right)+.17*np.maximum(left,right)
    pivot=smooth(.22,1.6,heel-toe)-smooth(.22,1.6,toe-heel)
    fixed=(1.-smooth(.08,.54,bottom))*(1.-smooth(.24,1.04,move))
    if m.clip=='DeathFront':fixed*=0.
    def filter1(q,sigma):
        if m.loop:
            out=gaussian_filter1d(q[:-1],sigma,mode='wrap')
            return np.r_[out,out[0]]
        return gaussian_filter1d(q,sigma,mode='nearest')
    lock=filter1(fixed,.88)
    lock*=1.-smooth(.42,1.60,bottom)
    lock*=1.-smooth(.95,2.70,move)
    lock=np.where(lock>.985,1.,np.where(lock<.015,0.,lock))
    if m.loop:lock[-1]=lock[0]
    pivot=filter1(pivot,.69)
    pivot=np.where(lock<.04,0.,pivot)
    assert (lock[bottom>=1.6]==0).all()
    assert (lock[move>=2.7]==0).all()
    assert np.isfinite(lock).all() and np.isfinite(pivot).all()
    return lock,pivot,bottom,move
def build():
    poses=np.load('work/poses.npz')
    skin=Skin('work/sculpt.npz')
    meta=json.loads(Path('work/poses.json').read_text())
    samples=max(r['frames'] for r in meta.values())
    out=[['Name']+[f'{f/30:.7f}'.rstrip('0').rstrip('.') for f in range(samples)]]
    for k in keys:
        m=Motion(k,poses[k],meta[k],skin)
        for s in ('l','r'):
            lock,pivot,base,drift=curve(m,s)
            print(k,s,'flat alpha ≥ 0.9',segment_runs(lock>=.9),'max drift',np.round(drift[lock>.9].max(initial=0.),3))
            for title,values in (('Lock',lock),('Pivot',pivot)):
                if m.loop:assert values[0]==values[-1]
                payload=np.pad(values,(0,samples-len(values)),mode='edge')
                out.append([k+'_'+title+'_'+s.upper()]+['%.4g'%v for v in payload])
    assert len(out)==65 and len(set(x[0] for x in out))==65
    with open('UE5/Docs/FootIK.csv','w',newline='') as f:csv.writer(f).writerows(out)
if __name__=='__main__':build()
