"""Inspect the saved .blend itself without changing or saving it."""
import bpy, json, re
from pathlib import Path
import numpy as np
data=bpy.data
arm=data.objects['Armature']
anims=json.loads(Path('UE5/Docs/Animations.json').read_text())
cache=np.load('work/poses.npz')
shortmeta=json.loads(Path('work/poses.json').read_text())
names=list(np.load('work/sculpt.npz')['names'])
rest=np.array([arm.data.bones[n].matrix_local for n in names])
scene=bpy.context.scene
print('initial',scene.frame_start,scene.frame_end,arm.animation_data.action.name,scene.render.fps,scene.render.fps_base,'active',bpy.context.view_layer.objects.active.name,'selected',[o.name for o in bpy.context.selected_objects],flush=True)
assert scene.render.fps / scene.render.fps_base==30
assert arm.animation_data.action.name=='AS_Saltbound_Idle'
assert set(data.actions.keys())==set(anims)
assert len(names)==40 and set(names)==set(arm.pose.bones.keys())
assert scene.frame_start==1 and scene.frame_end==anims[arm.animation_data.action.name]['frames']
for area in data.screens['Layout'].areas:
    if area.type=='DOPESHEET_EDITOR':
        sp=area.spaces.active
        print('Layout',sp.mode,'pose markers',sp.show_pose_markers,'show markers',sp.show_markers,flush=True)
results={}
for name,meta in anims.items():
    short=name.removeprefix('AS_Saltbound_')
    assert meta==shortmeta[short]
    action=data.actions[name]
    arm.animation_data.action=action
    n=meta['frames']
    assert action.use_fake_user and tuple(action.frame_range)==(1,n)
    wanted=[(k,x) for a,b in meta['hits'] for k,x in [('Strike in',a),('Strike out',b)]]
    wanted += [('Contact '+s.upper(),t)for t,s in meta['steps']]
    actual=[(re.sub(r'\.\d+$','',m.name),m.frame) for m in action.pose_markers]
    assert sorted(actual)==sorted(wanted),(name,actual,wanted)
    assert all(1<=m.frame<=n for m in action.pose_markers)
    expected={(f'pose.bones["{b}"].rotation_quaternion',i)for b in names for i in range(4)}|{('pose.bones["pelvis"].location',i)for i in range(3)}
    assert {(curve.data_path,curve.array_index) for curve in action.fcurves}==expected
    k=0
    for curve in action.fcurves:
        assert not curve.mute and curve.is_valid
        pts=curve.keyframe_points
        assert len(pts)==n
        co=np.empty((n,2),dtype='f')
        pts.foreach_get('co',co.ravel())
        assert np.isfinite(co).all() and np.all(co[:,0]==np.arange(1,n+1))
        assert all(pt.interpolation=='LINEAR' for pt in pts)
        k+=n
    poses=[]
    for t in range(1,n+1):
        scene.frame_set(t)
        poses.append(np.array([arm.pose.bones[b].matrix for b in names])[:,:3])
    expected=cache[short].astype(float)@rest
    deltas=np.asarray(poses)-expected
    pos_error=float(np.linalg.norm(deltas[:,:,:,3],axis=-1).max())
    rot_error=float(np.max(abs(deltas[:,:,:,:3])))
    assert pos_error < 0.002 and rot_error < 0.00001,(name,pos_error,rot_error)
    results[short]=dict(frames=n,custom_range=action.use_frame_range,cyclic=action.use_cyclic,keys=k,actual_markers=actual,
                       max_joint_error_cm=round(pos_error,6),max_rotation_entry_error=round(rot_error,8))
    print(short,results[short],flush=True)
print('totals',len(results),'frames',sum(v['frames']for v in results.values()),'keys',sum(v['keys']for v in results.values()),'markers',sum(len(v['actual_markers']) for v in results.values()),'joint error cm',max(v['max_joint_error_cm']for v in results.values()),flush=True)
Path("work/qa").mkdir(parents=True,exist_ok=True)
Path("work/qa/final_actions.json").write_text(json.dumps(results,indent=2))
