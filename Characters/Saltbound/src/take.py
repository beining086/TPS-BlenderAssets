"""Write a separate, one-shot root-motion reference from the smooth preview.
The 16-source Action library and skeleton are never overwritten.

blender -b Saltbound_V2.blend -t 1 --python-exit-code 1 -P src/take.py
"""
from pathlib import Path
import sys,json
import bpy
import numpy as np
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from root_motion import ARM,BONES,REST,SCENE,BASE,prepare_export,samples,export
from rig import joints

PATH=BASE/'work/fall/demo'
TMP=BASE/'work/take'
OUT=BASE/'Cinematic'
TEMP='AS_Saltbound_Encounter'
M=np.load(PATH/'scene.npz')
META=json.loads((PATH/'scene.json').read_text())
N=len(M['skin'])
assert META['count']==N==654 and META['fps']==30
assert [x['key'] for x in META['hits']]==['Swipe','Slam','Bite']
assert len(META['transitions'])==10 and M['offset'].shape==(N,3)
TMP.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)
def add_track(action,bone,prop,samples):
    assert len(samples)==N
    for i,col in enumerate(samples.T):
        f=action.fcurves.new(f'pose.bones["{bone}"].{prop}',index=i,action_group=bone)
        f.keyframe_points.add(N)
        f.keyframe_points.foreach_set('co',np.column_stack((np.arange(1,N+1),col)).astype('f').ravel())
        for k in f.keyframe_points:k.interpolation='LINEAR'
        f.update()
def quaternions(rot):
    # Blender quaternion order is WXYZ. Flip equivalent keys before baking
    # to keep the sampled path in one hemisphere, including rapid turns.
    q=np.array([tuple(Matrix(r.tolist()).to_quaternion().normalized()) for r in rot])
    q[1:]*=np.cumprod(np.where(np.sum(q[1:]*q[:-1],axis=1)<0.,-1.,1.))[:,None]
    return q

def build():
    bpy.ops.object.select_all(action='DESELECT')
    ARM.select_set(True);bpy.context.view_layer.objects.active=ARM
    bpy.data.objects['SK_Saltbound'].hide_set(True)
    ARM.animation_data.action=None
    assert np.allclose(ARM.matrix_world,np.eye(4))
    names=list(joints());ids=[names.index(b.name) for b in BONES]
    skin=np.tile(np.eye(4),(N,len(BONES),1,1))
    skin[:,:,:3]=M['skin'][:,ids]
    skin[:,:,:3,3]+=M['offset'][:,None]
    target=skin@REST
    action=bpy.data.actions.new(TEMP)
    for j,b in enumerate(BONES):
        bind=REST[j]
        if b.parent is None:
            assert b.name=='root'
            local=np.linalg.inv(bind)@target[:,j]
        else:
            p=ARM.data.bones.find(b.parent.name)
            local=np.linalg.inv(bind)@REST[p]@np.linalg.inv(target[:,p])@target[:,j]
        if b.name in ('root','pelvis'):
            add_track(action,b.name,'location',local[:,:3,3])
        else:
            assert np.max(abs(local[:,:3,3]))<.001
        add_track(action,b.name,'rotation_quaternion',quaternions(local[:,:3,:3]))
    action.use_frame_range=True
    action.frame_start=1;action.frame_end=N
    action.use_fake_user=True
    for t in META['transitions']:
        action.pose_markers.new(t['source']+' > '+t['target']).frame=t['start']
    for t in META['hits']:
        action.pose_markers.new(t['key']+' in').frame=t['start']
        action.pose_markers.new(t['key']+' out').frame=t['end']
    poses=samples(action,1,N)
    error=np.linalg.norm(poses[:,:,:3,3]-target[:,:,:3,3],axis=2)
    print('Reference take',N,'pose error cm',error.max(),flush=True)
    assert error.max()<.001 and np.max(np.abs(poses[:,:,:3,:3]-target[:,:,:3,:3]))<.00005
    # Save only an Action datablock for users who want to append it to
    # Saltbound_V2.blend. No mesh, alternate skeleton, camera or external link.
    bpy.data.libraries.write(str(TMP/'Encounter_Action.blend'),{action},fake_user=True,compress=True)
    ARM.animation_data.action=None
    prepare_export(action)
    fbx_samples=samples(action,0,N)
    assert np.max(abs(poses-fbx_samples))<.0002
    export(TMP/(TEMP+'.fbx'),N)
    manifest={k:META[k] for k in ('count','fps','frame_origin','hits','transitions')}
    manifest.update(fbx=TEMP+'.fbx',name=TEMP,duration_s=round((N-1)/30,7),
                    forward_cm=round(float(-M['offset'][-1,1]),4),loop=False,
                    reference='One continuous take. No extra gameplay animations. Strip no keys on import.',
                    max_joint_deviation_cm=round(float(error.max()),8))
    (TMP/'Take.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
    for name in [TEMP+'.fbx','Encounter_Action.blend','Take.json']:(TMP/name).replace(OUT/name)

if __name__=='__main__':build()
