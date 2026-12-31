"""Reload the optional start/stop actions and FBX clips on an unmodified skeleton.

Run from v2:
  blender -b --factory-startup -t 1 --python-exit-code 1 -P src/verify_bridges.py -- --godot
Requires the original bridge caches. No Unreal Editor session is used.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_bridges import BASE, KEYS, NAMES, PREFIX, LIBRARY, markers, read_source

import bpy
import numpy as np
import rig
from validate import load, check, hierarchy
from verify_root import (AXES, GDSCRIPT, FPS, small, rest_matrices, sample_blender,
                         load_godot)


def clip_at(arm, frame):
    whole=int(np.floor(frame))
    bpy.context.scene.frame_set(whole,subframe=float(frame-whole))
    return np.array([arm.matrix_world @ arm.pose.bones[b].matrix for b in NAMES])


def original_poses(arm, tree, rest, fmt, sources):
    """Inspect both boundary phases in the actual base animation FBXs."""
    targets={(m[k],m[k+'_frame']) for m,_,_ in sources.values() for k in ('source','target')}
    poses={}
    for key in sorted({k for k,_ in targets}):
        path=BASE/'UE5/Animations'/('AS_Saltbound_'+key+'.fbx')
        incoming,_,objects,axes=load(path,True)
        check(hierarchy(incoming)==tree and fmt==axes,key+' original hierarchy')
        small(rest_matrices(incoming,NAMES),rest,key+' original bind pose',.002)
        action=incoming.animation_data.action
        arm.animation_data_create().action=action
        lo,hi=action.frame_range
        for clip,f in targets:
            if clip!=key:continue
            check(1<=f<=hi-lo+1,key+' phase outside original clip')
            poses[key,f]=clip_at(arm,lo+f-1)
        arm.animation_data_clear()
        for obj in objects:bpy.data.objects.remove(obj,do_unlink=True)
    return poses


def sample_library(output,arm,sources):
    with bpy.data.libraries.load(str(output/LIBRARY),link=False) as (src,dst):
        check(set(src.actions)=={PREFIX+k for k in KEYS},'Action library names')
        check(not src.meshes and not src.armatures and not src.objects,'library contains objects')
        dst.actions=list(src.actions)
    result={}
    for key,(meta,_,_) in sources.items():
        action=bpy.data.actions[PREFIX+key]
        n=meta['frames']
        check(action.library is None,'unexpected linked Action')
        print('Appended',action.name,'fake user',action.use_fake_user,flush=True)
        check(action.use_frame_range and not action.use_cyclic and tuple(action.frame_range)==(1,n),
              key+' wrong frame range')
        events=[(re.sub(r'\.\d{3}$','',m.name),m.frame) for m in action.pose_markers]
        check(sorted(events)==sorted(markers(meta)),key+' invalid phase/contact markers')
        check(len(action.fcurves)==166 and all(len(f.keyframe_points)==n for f in action.fcurves),
              key+' incomplete animation channels')
        arm.animation_data_create().action=action
        samples,world=[],[]
        for t in range(1,n+1):
            samples.append(clip_at(arm,t))
            world.append(np.array(arm.matrix_world))
        arm.animation_data_clear()
        result[key]=(np.array(samples),np.array(world),len(events))
    return result


def compare(key, data, expected, poses, canonical):
    meta,skin,offset=expected
    n=meta['frames']
    matrices,objects=data[:2]
    check(matrices.shape==(n,40,4,4) and np.isfinite(matrices).all(),key+' invalid samples')
    change=float(np.max(np.abs(objects-objects[0])))
    check(change<.00001,key+' animated Armature object')
    root=NAMES.index('root')
    delta=matrices[:,root] @ np.linalg.inv(canonical[root])
    planned=np.repeat(np.eye(4)[None],n,axis=0)
    planned[:,:3,3]=offset
    rm=small(delta,planned,key+' root path',.002)
    start=small(delta[0],np.eye(4),key+' first frame',.002)
    # The baker integrates the supplied instantaneous speed with the trapezoid rule.
    speed=np.asarray(meta['speed_cm_s'])
    check(speed.shape==(n,),key+' expected per-sample speeds')
    actual=-np.diff(delta[:,1,3])*FPS
    deviation=float(abs(actual-(speed[:-1]+speed[1:])*.5).max())
    check(deviation<.01,key+' root displacement and speed metadata do not agree')
    reference=skin @ canonical
    stripped=np.linalg.inv(delta)[:,None] @ matrices
    pose=small(stripped[:,:,:3,:],reference,key+' removed root pose',.003)
    # Reapply the authored body motion and check the actual joint endpoints,
    # independent of how each FBX client estimates lengths for terminal bones.
    desired=skin.copy()
    desired[:,:,:,3]+=offset[:,None,:]
    joints=rig.joints()
    points=np.array([[(*joints[b][i],1.) for i in (0,1)] for b in NAMES]).transpose(0,2,1)
    local=np.linalg.inv(canonical) @ points
    errors=np.linalg.norm(matrices[:,:,:3,:] @ local - desired @ points,axis=2)
    check(float(errors.max())<.003,key+' endpoint deviation')
    boundary={}
    for s,i in (('source',0),('target',-1)):
        m=poses[meta[s],meta[s+'_frame']]
        d,a=small(stripped[i],m,key+' '+s+' phase',.01)
        boundary[s+'_phase_error_cm']=d
        boundary[s+'_phase_error_deg']=a
    return dict(max_armature_object_matrix_change=round(change,9),
                start_error_cm=start[0],start_error_deg=start[1],
                end_blender_xyz_cm=delta[-1,:3,3].round(6).tolist(),
                max_root_error_cm=rm[0],max_root_error_deg=rm[1],
                max_interval_speed_error_cm_s=round(deviation,7),
                max_unrooted_bone_error_cm=pose[0],max_unrooted_bone_error_deg=pose[1],
                max_head_error_cm=round(float(errors[:,:,0].max()),7),
                max_tail_error_cm=round(float(errors[:,:,1].max()),7),**boundary)


def godot_samples(work,files,sources,tree,rest):
    work.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=work) as tmp:
        root=Path(tmp).resolve()
        (root/'project.godot').write_text('config_version=5\n[threading]\nworker_pool/max_threads=1\n')
        (root/'sample.gd').write_text(GDSCRIPT)
        env=dict(os.environ,**{k:str(root/k)for k in
                 ('XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME')})
        cmd=['godot','--headless','--single-threaded-scene','--path',str(root),
             '--script','sample.gd','--',*[str(p) for p in files.values()]]
        subprocess.run(cmd,env=env,timeout=180,check=True)
        entries=json.loads((root/'data.json').read_text())
        check(len(entries)==4,'ufbx file count')
        data={k:load_godot(root,p,sources[k][0]['frames'],entries,tree,NAMES,rest)
              for k,p in files.items()}
        version=subprocess.check_output(['godot','--version'],text=True,env=env).strip()
        return data,version


def sole_weights(mesh):
    """Weights of actual tread vertices on the imported base mesh."""
    groups=[NAMES.index(g.name) for g in mesh.vertex_groups]
    soles={}
    for side in ('l','r'):
        candidates={NAMES.index(k+'_'+side) for k in ('foot','ball')}
        vertices=[]
        for v in mesh.data.vertices:
            if v.co.z>=8 or groups[max(v.groups,key=lambda g:g.weight).group] not in candidates:
                continue
            w=np.zeros(len(NAMES))
            for g in v.groups:
                w[groups[g.group]]=g.weight
            vertices.append(((*v.co,1.),w/w.sum()))
        pts=np.array([row[0] for row in vertices])
        weights=np.array([row[1] for row in vertices])
        soles[side]=((weights[:,:,None]*pts[:,None,:]).reshape(len(pts),-1),pts[:,1])
    return soles


def foot_contacts(poses,rest,soles,meta):
    """Report heel and toe support separately from deliberate toe pivots."""
    skin=poses @ np.linalg.inv(rest)
    total=len(poses)
    transforms=skin[:,:,:3,:].transpose(0,2,1,3).reshape(total*3,-1)
    rows={}
    distances=[]
    for side,(weighted,y) in soles.items():
        xyz=(transforms @ weighted.T).reshape(total,3,-1)
        z=xyz[:,2]
        clearance=z.min(1)
        planted=(z[:,y>2].min(1)<.45)&(z[:,y<-13].min(1)<.45)
        edges=np.flatnonzero(np.diff(np.r_[False,planted,False]))
        xy=xyz[:,:2].mean(axis=2)
        runs=[(a,b) for a,b in edges.reshape(-1,2) if b-a>=3]
        drift=max((float(np.linalg.norm(xy[a:b]-xy[a],axis=1).max())for a,b in runs),default=0.)
        rows[side]=dict(min_height_cm=round(float(clearance.min()),5),
                        flat_stance_count=len(runs),max_flat_excursion_cm=round(drift,5))
        for f,s in meta.get('steps',[]):
            if s.lower()==side:
                distances.append([int(f),side,round(float(clearance[f-1]),5)])
    return dict(boots=rows,step_clearance_cm=sorted(distances))


def verify(folder,output,work,godot):
    sources={k:read_source(folder,k) for k in KEYS}
    files={k:output/'Animations'/(PREFIX+k+'.fbx') for k in KEYS}
    check(set(files.values())==set((output/'Animations').glob('*.fbx')),'four FBXs required')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    scene.render.fps=FPS
    scene.render.fps_base=1
    original=rig.build()
    tree=hierarchy(original)
    canonical=rest_matrices(original,NAMES)
    bpy.data.objects.remove(original,do_unlink=True)
    arm,mesh,_,fmt=load(BASE/'UE5/Mesh/SK_Saltbound.fbx',False)
    rest=rest_matrices(arm,NAMES)
    check(fmt[1]==AXES and hierarchy(arm)==tree,'base FBX format or hierarchy')
    check(len(tree)==40 and [k for k,p in tree.items()if p is None]==['root'],'root')
    small(rest,canonical,'base skeleton bind pose',.002)
    check(mesh.find_armature()==arm,'unbound mesh')
    soles=sole_weights(mesh)
    bpy.data.objects.remove(mesh,do_unlink=True)
    poses=original_poses(arm,tree,rest,fmt,sources)
    library=sample_library(output,arm,sources)
    clips={}
    for key,path in files.items():
        meta=sources[key][0]
        lib=compare(key,library[key],sources[key],poses,canonical)
        lib['markers']=library[key][2]
        sampled=sample_blender(path,meta,arm,tree,NAMES,fmt,rest)
        result=compare(key,sampled,sources[key],poses,canonical)
        result['rest_error_cm'],result['rest_error_deg']=sampled[2]
        clips[path.stem]=dict(source=meta['source'],source_frame=meta['source_frame'],
            target=meta['target'],target_frame=meta['target_frame'],frames=meta['frames'],
            duration_s=round((meta['frames']-1)/FPS,8),distance_cm=meta['distance_cm'],
            steps=meta.get('steps',[]),blender=result,library=lib,
            foot_contacts=foot_contacts(sampled[0],rest,soles,meta))
        print(key, result,flush=True)
    report=dict(reader='Blender '+bpy.app.version_string,fbx=fmt[0],unit='cm',fps=FPS,
        frame_origin=1,up='+Z',forward='-Y',bones=len(tree),root_bone='root',
        all_frames_checked=True,library_checked=True,compared_with_source=True,
        compared_with_in_place_endpoints=True,library_name=LIBRARY,animation_count=len(files),
        frame_count=sum(r['frames'] for r in clips.values()),clips=clips)
    if godot:
        other,version=godot_samples(work,files,sources,tree,rest)
        report['second_reader']='Godot FBXDocument (ufbx) '+version
        for key,data in other.items():
            result=compare(key,data,sources[key],poses,canonical)
            result['tracks']=data[2]
            clips[PREFIX+key]['ufbx']=result
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--input',type=Path,default=BASE/'work/bridges')
    ap.add_argument('--output',type=Path,default=BASE/'StartsStops')
    ap.add_argument('--work',type=Path,default=BASE/'work/bridges_export')
    ap.add_argument('--godot',action='store_true')
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    output=args.output.resolve()
    report=verify(args.input.resolve(),output,args.work,args.godot)
    (output/'Docs').mkdir(exist_ok=True,parents=True)
    text=json.dumps(report,indent=2,allow_nan=False)+'\n'
    (output/'Docs/Readback.json').write_text(text,encoding='utf-8')
    print('Verified',report['animation_count'],'start/stop takes over',report['frame_count'],'frames.')
