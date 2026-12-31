"""Check the optional Encounter FBX against every frame of the original cinematic.

From v2/ (Blender 4.3, Godot 4.7):
  blender -b --factory-startup -t 1 --python-exit-code 1 -P src/verify_take.py -- \
      --godot --report Cinematic/Readback.json

Both readers evaluate the exported keyframes. Bone tips use the original
rig's local offsets, because FBX does not store exact Blender edit-bone tails.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import numpy as np
import rig
from validate import load, check, hierarchy
from verify_root import (GDSCRIPT, AXES, FPS, rest_matrices, sample_blender,
                         small, load_godot)


BASE = Path(__file__).resolve().parents[1]
TAKE = 'AS_Saltbound_Encounter'
COUNT = 654


def load_source(base, names):
    folder = base/'work/fall/demo'
    metadata = json.loads((folder/'scene.json').read_text(encoding='utf-8'))
    with np.load(folder/'scene.npz') as f:
        skin = f['skin'].astype(float)
        offset = f['offset'].astype(float)
    check(metadata['fps']==FPS and metadata['count']==COUNT, 'unexpected source timing')
    check(skin.shape==(COUNT,len(names),3,4) and offset.shape==(COUNT,3),'bad source dimensions')
    check(np.isfinite(skin).all() and np.isfinite(offset).all(),'nonfinite source poses')
    check(np.allclose(skin[:,names.index('root')],np.eye(4)[:3]), 'source root must be local')
    check(abs(offset[0]).max()<1.e-5 and abs(offset[:,[0,2]]).max()<1.e-5,'unexpected root axes')
    check(np.diff(offset[:,1]).max()<1.e-5 and abs(offset[-1,1]+1139.2)<.001,'unexpected distance')
    distances = np.array([frame['distance'] for frame in metadata['frames']])
    check(np.max(abs(distances+offset[:,1]))<.001,'scene metadata and poses disagree')
    # Position each pose in the world of the staged shot, without introducing
    # the camera edits or shifting the armature object itself.
    skin[:,:,:,3] += offset[:,None,:]
    return skin, offset


def measure(sample, names, canonical, source, offset):
    frames, objects = sample[:2]
    check(frames.shape==(COUNT,len(names),4,4) and np.isfinite(frames).all(), 'missing poses')
    object_change = float(np.max(np.abs(objects - objects[0])))
    check(object_change<.00001, 'Armature object moves')
    expected = source @ canonical
    d, angle = small(frames[:,:,:3,:], expected, 'posed joints', .005)
    rid = names.index('root')
    # Both the bind axes and the first pose are checked. The joint's authored
    # rest rotation must be removed before measuring the extraction transform.
    travel = frames[:,rid] @ np.linalg.inv(canonical[rid])
    target = np.repeat(np.eye(4)[None],COUNT,axis=0)
    target[:,:3,3] = offset
    root_d, root_angle = small(travel,target,'root motion',.002)
    start_d, start_angle = small(travel[0],np.eye(4),'root at frame one',.001)
    joints = rig.joints()
    # Independently evaluate the authored heads and tips from the skin cache.
    # Convert bind endpoints to bone-local space for each reader's sampled pose.
    endpoints = np.array([[(*joints[b][i],1.) for i in (0,1)] for b in names]).transpose(0,2,1)
    local = np.linalg.inv(canonical) @ endpoints
    wanted = source @ endpoints
    actual = frames[:,:,:3,:] @ local
    diffs = np.linalg.norm(actual - wanted,axis=2)
    check(np.isfinite(diffs).all() and diffs.max()<.005,'head or tail differs from source')
    head, tail = diffs.max(axis=(0,1))
    i,j,k = np.unravel_index(np.argmax(diffs),diffs.shape)
    return dict(max_armature_object_matrix_change=round(object_change,9),
                start_error_cm=start_d, start_error_deg=start_angle,
                end_blender_xyz_cm=np.round(travel[-1,:3,3],6).tolist(),
                max_root_error_cm=root_d, max_root_error_deg=root_angle,
                max_head_error_cm=round(float(head),7), max_tail_error_cm=round(float(tail),7),
                max_joint_position_error_cm=d, max_bone_rotation_error_deg=angle,
                largest_endpoint_error_at=dict(frame=int(i+1), bone=names[j], point=('head','tail')[k]))


def sample_ufbx(path, work, tree, names, rest):
    work.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=work) as temp:
        tmp = Path(temp).resolve()
        (tmp/'project.godot').write_text('config_version=5\n[threading]\nworker_pool/max_threads=1\n')
        (tmp/'sample.gd').write_text(GDSCRIPT)
        env = dict(os.environ, **{k:str(tmp/k) for k in
                   ('XDG_CACHE_HOME','XDG_DATA_HOME','XDG_CONFIG_HOME')})
        command = ['godot','--headless','--single-threaded-scene','--path',str(tmp),
                   '--script','sample.gd','--',str(path)]
        subprocess.run(command, env=env, check=True, timeout=180)
        entries = json.loads((tmp/'data.json').read_text())
        sample = load_godot(tmp,path,COUNT,entries,tree,names,rest)
        version = subprocess.check_output(['godot','--version'],text=True,env=env).strip()
        return sample, version


def verify(base, work, godot):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    scene.render.fps=FPS
    scene.render.fps_base=1
    original=rig.build()
    tree=hierarchy(original)
    names=list(rig.joints())
    canonical=rest_matrices(original,names)
    bpy.data.objects.remove(original,do_unlink=True)
    template,mesh,_,fmt=load(base/'UE5/Mesh/SK_Saltbound.fbx',False)
    check(fmt[1]==AXES and tree==hierarchy(template),'axes or bind hierarchy mismatch')
    check(len(tree)==40 and [b for b,p in tree.items() if p is None]==['root'],'root hierarchy')
    check(mesh.find_armature()==template,'mesh is not bound')
    rest=rest_matrices(template,names)
    bind=small(rest,canonical,'mesh against original rig',.002)
    bpy.data.objects.remove(mesh,do_unlink=True)
    source,offset=load_source(base,names)
    path=base/'Cinematic'/(TAKE+'.fbx')
    sample=sample_blender(path,{'frames':COUNT},template,tree,names,fmt,rest)
    result=dict(take=TAKE, reader='Blender '+bpy.app.version_string, fbx=fmt[0],
                unit='cm',up='+Z',forward='-Y',fps=FPS,frame_count=COUNT,frame_origin=1,
                duration_seconds=(COUNT-1)/FPS,animation_count=1,bones=len(tree),root_bone='root',
                distance_cm=round(float(-offset[-1,1]),2),all_frames_checked=True,
                compared_with_source=True,checked_endpoints_per_reader=2*COUNT*len(tree),
                tail_basis='authored local endpoint vectors from rig.joints',
                mesh_bind_error_cm=bind[0],mesh_bind_error_deg=bind[1],
                blender=measure(sample,names,canonical,source,offset))
    result['blender']['rest_error_cm'], result['blender']['rest_error_deg'] = sample[2]
    print('Blender',result['blender'],flush=True)
    if godot:
        second,version=sample_ufbx(path,work,tree,names,rest)
        result['second_reader']='Godot FBXDocument (ufbx) '+version
        result['ufbx']=measure(second,names,canonical,source,offset)
        result['ufbx']['tracks']=second[2]
        print('ufbx',result['ufbx'],flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',type=Path,default=BASE)
    parser.add_argument('--work',type=Path,default=BASE/'work/qa/take')
    parser.add_argument('--godot',action='store_true')
    parser.add_argument('--report',type=Path)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    report=verify(args.base.resolve(),args.work,args.godot)
    if args.report:
        args.report.parent.mkdir(exist_ok=True,parents=True)
        args.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print('Verified',report['take'],report['frame_count'],'frames')
