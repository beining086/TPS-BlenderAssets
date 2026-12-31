"""Bake four short root-motion starts and stops without changing Saltbound_V2.blend.

Run from v2:
  blender -b Saltbound_V2.blend -t 1 --python-exit-code 1 -P src/build_bridges.py
Then verify_bridges.py in a fresh Blender process. Input comes from
work/bridges/{key}.{npz,json}. The library is Action data only.
"""
import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for env in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[env] = '1'
BASE = next(p for p in Path(__file__).resolve().parents if (p/'src/rig.py').is_file())
sys.path.insert(0, str(BASE/'src'))

import bpy
from mathutils import Matrix
import numpy as np
import rig

KEYS = ('IdleToWalk', 'WalkToIdle', 'IdleToRun', 'RunToIdle')
PREFIX = 'AS_Saltbound_RM_'
LIBRARY = 'StartsStops_Actions.blend'
NAMES = list(rig.joints())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_source(folder,key):
    meta = json.loads((folder/(key+'.json')).read_text(encoding='utf-8-sig'))
    with np.load(folder/(key+'.npz')) as archive:
        skin = archive['skin'].astype(float)
        offset = archive['offset'].astype(float)
    n = meta['frames']
    require(n > 1 and meta['fps'] == 30, key+' timing')
    require(meta['source']+'To'+meta['target']==key,key+' clip names')
    require(skin.shape==(n,40,3,4) and offset.shape==(n,3), key+' dimensions')
    require(np.isfinite(skin).all() and np.isfinite(offset).all(), key+' nonfinite data')
    require(np.allclose(skin[:,NAMES.index('root')], np.eye(4)[:3], atol=1.e-6),
            key+' root must be stored separately')
    require(np.max(abs(offset[0]))<.0001 and abs(offset[:,[0,2]]).max()<.0001,
            key+' expected forward motion from the origin')
    require(abs(offset[-1,1]+meta['distance_cm'])<.01,key+' final distance')
    require(all(1<=f<=n and s.lower() in ('l','r') for f,s in meta.get('steps',[])),
            key+' invalid foot contacts')
    return meta, skin, offset


def markers(meta):
    def label(which):
        return f"{meta[which]} F{meta[which+'_frame']:g}"
    return [('From '+label('source'),1),('To '+label('target'),meta['frames'])] + [
        ('Contact '+s.upper(),int(frame)) for frame,s in meta.get('steps',[])]


def curves(action, bone, prop, values):
    for i,column in enumerate(values.T):
        curve = action.fcurves.new(f'pose.bones["{bone}"].{prop}',index=i,action_group=bone)
        keys = curve.keyframe_points
        keys.add(len(column))
        keys.foreach_set('co',np.column_stack((np.arange(1,len(column)+1),column)).astype('f').ravel())
        for pt in keys:
            pt.interpolation='LINEAR'
        curve.update()


def continuous_quaternions(matrices):
    q = np.array([tuple(Matrix(r.tolist()).to_quaternion().normalized()) for r in matrices])
    # Sign flips represent the same rotation, but make interpolation unstable.
    q[1:] *= np.cumprod(np.where((q[1:]*q[:-1]).sum(axis=1)<0.,-1.,1.))[:,None]
    return q


def bake(key, meta, skin, offset, exporter):
    names = [bone.name for bone in exporter.BONES]
    order = [NAMES.index(b) for b in names]
    n = meta['frames']
    bind = exporter.REST
    world = np.tile(np.eye(4),(n,len(names),1,1))
    world[:,:,:3,:] = skin[:,order]
    world[:,:,:3,3] += offset[:,None,:]
    posed = world @ bind
    action = bpy.data.actions.new(PREFIX+key)
    require(action.name==PREFIX+key,key+' Action already exists')
    for i,bone in enumerate(exporter.BONES):
        basis = np.linalg.inv(bind[i])
        if bone.parent is not None:
            pi = names.index(bone.parent.name)
            basis = basis @ bind[pi] @ np.linalg.inv(posed[:,pi])
        local = basis @ posed[:,i]
        if bone.name in ('root','pelvis'):
            curves(action,bone.name,'location',local[:,:3,3])
        else:
            require(np.max(np.abs(local[:,:3,3]))<.001, key+' disconnected '+bone.name)
        curves(action,bone.name,'rotation_quaternion',continuous_quaternions(local[:,:3,:3]))
    action.use_fake_user = True
    action.use_frame_range = True
    action.frame_start,action.frame_end = 1,n
    action.use_cyclic=False
    for label,frame in markers(meta):
        action.pose_markers.new(label).frame=frame
    evaluated = exporter.samples(action,1,n)
    d = float(np.linalg.norm((evaluated-posed)[:,:,:3,3],axis=-1).max())
    r = float(abs((evaluated-posed)[:,:,:3,:3]).max())
    require(d<.002 and r<.00002,f'{key} source deviations {d} cm / {r}')
    print(action.name,n,'frames,',meta['distance_cm'],'cm, max source error',d,'cm',flush=True)
    return action, evaluated


def build(folder, output):
    import root_motion as exporter
    scene=exporter.SCENE
    arm=exporter.ARM
    require(Path(bpy.data.filepath).resolve()==BASE/'Saltbound_V2.blend','load Saltbound_V2.blend')
    require(scene.render.fps/scene.render.fps_base==30 and abs(scene.unit_settings.scale_length-.01)<1.e-8,
            'expected cm and 30 FPS')
    require(set(arm.pose.bones.keys())==set(NAMES) and len(arm.pose.bones)==40,
            'wrong armature')
    require(not arm.animation_data.nla_tracks,'unexpected NLA contributions')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.data.objects['SK_Saltbound'].hide_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active=arm
    (output/'Animations').mkdir(exist_ok=True,parents=True)
    authored=[]
    for key in KEYS:
        meta,skin,offset=read_source(folder,key)
        action,poses=bake(key,meta,skin,offset,exporter)
        authored.append(action)
        # Export a temporary copy. The user-facing Action remains one-based
        # with its original range, phase markers and no extra rest key.
        tmp=action.copy()
        tmp.use_fake_user=False
        exporter.prepare_export(tmp)
        evaluated=exporter.samples(tmp,0,len(poses))
        require(np.max(abs(evaluated-poses))<.0001,key+' reindexing changed the pose')
        exporter.export(output/'Animations'/(action.name+'.fbx'),len(poses))
        arm.animation_data.action=None
        bpy.data.actions.remove(tmp)
    bpy.data.libraries.write(str(output/LIBRARY),set(authored),fake_user=True,compress=True)
    print('Baked',len(authored),'Actions without modifying the base project.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,default=BASE/'work/bridges')
    parser.add_argument('--output',type=Path,default=BASE/'StartsStops')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    build(args.input.resolve(),args.output.resolve())
