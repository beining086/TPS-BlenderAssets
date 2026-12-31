"""Fixed-camera framing checks using the skinned surface at all frames."""
import numpy as np
from math import sin,cos,radians
from scipy.sparse import csr_matrix
from functools import lru_cache
DIRECTIONS={'Walk':(0,-1),'Limp':(0,-1),'Run':(0,-1),'Backpedal':(0,1),'StrafeL':(1,0),'StrafeR':(-1,0)}
def camera(a,b):
    a,b=radians(a),radians(b)
    return np.array([[cos(a),sin(a),0],[-sin(a)*sin(b),cos(a)*sin(b),cos(b)],[sin(a)*cos(b),-cos(a)*cos(b),sin(b)]],dtype='f')
@lru_cache(maxsize=1)
def skin():
    m=np.load('work/sculpt.npz')
    P=m['P'];G=m['G']
    ix,ib=np.nonzero(G)
    w=np.c_[P[ix],np.ones(len(ix),'f')]*G[ix,ib,None]
    return csr_matrix((w.ravel(),(ix.repeat(4),(ib[:,None]*4+np.arange(4)).ravel())),shape=(len(P),4*G.shape[1]),dtype='f')
def bounds(poses,views,ar=1.09,dist=850.,edge=.045,subset=None):
    out=[]
    transform=skin() if subset is None else skin()[subset]
    for angle,elev,center,yaw in views:
        radius=np.array([(1.-edge*2)*ar,1.-edge*2],dtype='f')
        center=np.array(center,'f')
        span=[]
        for i,pose in enumerate(poses):
            rot=camera(angle-yaw*i/(len(poses)-1),elev)
            cloud=transform@pose.transpose(0,2,1).reshape(-1,3)
            xy=cloud@rot.T-center@rot.T
            xy=xy[:,:2]*(dist/(dist-xy[:,2:]))
            span.append([xy.min(0),xy.max(0)])
        span=np.asarray(span)
        lo=span[:,0].min(0);hi=span[:,1].max(0)
        # Compensate for uneven margins without panning with the subject.
        da,db=(hi+lo)*.5
        center=center+(da*rot[0]+db*rot[1])*(1. if not yaw else 0.)
        H=(np.max((hi-lo)/radius)*1.02 if not yaw else 2*np.max(np.maximum(abs(lo),abs(hi))/radius))
        out.append((angle,elev,tuple(float(x) for x in center),float(H)))
    return out
