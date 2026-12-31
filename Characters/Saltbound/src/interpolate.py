"""Evaluate the authored 30 Hz action chain at 60 Hz without speed changes."""
import numpy as np
from scipy.spatial.transform import Rotation
from rig import joints

def half_samples(poses):
    ref=joints();names=list(ref)
    P=[names.index(b) if b else 0 for _,_,b in ref.values()]
    H=np.array([a for a,_,_ in ref.values()])
    data=poses.astype(float)
    R=data[...,:3]
    relative=np.swapaxes(R[:,P],-2,-1)@R
    Q=Rotation.from_matrix(relative.reshape(-1,3,3)).as_quat().reshape((len(R),len(P),4))
    second=np.roll(Q,-1,0);second[-1]=Q[-1]
    mid=Q+second*np.where(np.sum(Q*second,axis=-1,keepdims=True)<0,-1.,1.)
    m=Rotation.from_quat(mid.reshape(-1,4)).as_matrix().reshape(R.shape)
    hips=R[:,1]@H[1]+data[:,1,:,3]
    result=np.empty_like(data)
    for j,p in enumerate(P):
        if j:
            m[:,j]=m[:,p]@m[:,j]
            position=result[:,p,:,:3]@H[j]+result[:,p,:,3]
        else:position=np.zeros((len(data),3))
        if j==1:
            position=(hips+np.roll(hips,-1,0))*.5
            position[-1]=hips[-1]
        result[:,j,:,:3]=m[:,j]
        result[:,j,:,3]=position-m[:,j]@H[j]
    output=np.empty((2*len(poses),*poses.shape[1:]),'f')
    output[::2]=poses;output[1::2]=result
    output[-1]=poses[-1]
    return output
