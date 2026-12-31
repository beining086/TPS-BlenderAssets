"""Re-sample the actual 30 fps Blender actions at half frames for review."""
import bpy,sys,os,json
sys.path.insert(0,os.path.abspath('src'))
import numpy as np
import motion,rig
arm=rig.build()
rst={k:b.matrix_local.inverted() for k,b in arm.data.bones.items()}
out={}
names=list(rig.joints())
for name,meta,fn in motion.clips():
    act=motion.bake(arm,motion.Solver(arm),name,meta['frames']-1,fn)
    arm.animation_data_create().action=act
    frames=[]
    for i in range(2*meta['frames']-1):
        bpy.context.scene.frame_set(i//2+1,subframe=float(i%2)/2)
        frames.append([np.array(arm.pose.bones[k].matrix@rst[k])[:3] for k in names])
    out[name]=np.array(frames,dtype='f')
    print('Sampled',name,len(frames),flush=True)
folder=os.getenv('SAMPLE_DIR','work/attack')
np.savez(os.path.join(folder,'poses60.npz'),**out)
