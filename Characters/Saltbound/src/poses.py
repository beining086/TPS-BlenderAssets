import bpy,sys,os,json
sys.path.insert(0,os.path.abspath('src'))
import numpy as np
import motion,rig
arm=rig.build()
def rest():return {k:b.matrix_local.inverted() for k,b in arm.data.bones.items()}
rst=rest()
table={}
out={}
names=list(rig.joints())
for name,meta,fn in motion.clips():
    act=motion.bake(arm,motion.Solver(arm),name,meta['frames']-1,fn)
    arm.animation_data_create().action=act
    frames=[]
    for i in range(meta['frames']):
        bpy.context.scene.frame_set(i+1)
        frames.append([np.array(arm.pose.bones[k].matrix@rst[k])[:3] for k in names])
    out[name]=np.array(frames,dtype='f')
    table[name]=meta
    np.savez(os.path.join(os.getenv('SAMPLE_DIR','work'),'poses_temp.npz'),**out)
    os.replace(os.path.join(os.getenv('SAMPLE_DIR','work'),'poses_temp.npz'),os.path.join(os.getenv('SAMPLE_DIR','work'),'poses.npz'))
    json.dump(table,open(os.path.join(os.getenv('SAMPLE_DIR','work'),'poses.json'),'w'),ensure_ascii=False)
