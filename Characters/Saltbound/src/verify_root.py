"""Read all Saltbound RM and in-place FBX pairs, using the exported mesh as reference.

Run from v2 with Blender 4.3, adding --godot to cross-check with Godot 4.7 ufbx:
  blender -b --factory-startup -t 1 --python-exit-code 1 -P src/verify_root.py -- \
      --godot --report RootMotion/Docs/Readback.json

A root transform is measured relative to the reference pose. The bind orientation
itself is not required to be identity. The scene object must stay stationary.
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
from validate import load, check, hierarchy


BASE = Path(__file__).resolve().parents[1]
DIRECTIONS = dict(Walk=(0,-1), Limp=(0,-1), Run=(0,-1), Backpedal=(0,1),
                  StrafeL=(1,0), StrafeR=(-1,0), TurnL=(0,0), TurnR=(0,0))
SOURCE = 'AS_Saltbound_'
PREFIX = SOURCE + 'RM_'
AXES = (2, 1, 1, 1, 0, -1)
FPS = 30


def expected_motion(key, info):
    count = info['frames']
    t = np.arange(count)
    move = np.repeat(np.eye(4)[None, :, :], count, axis=0)
    move[:, :2, 3] = (t[:, None] / FPS * info['speed_cm_s']) * np.array(DIRECTIONS[key])
    # UE positive yaw turns right. In Blender the enemy faces -Y and left is +X.
    a = np.deg2rad(-info['yaw_deg'] * t / (count - 1))
    move[:, 0, 0] = move[:, 1, 1] = np.cos(a)
    move[:, 1, 0] = np.sin(a)
    move[:, 0, 1] = -np.sin(a)
    return move


def errors(a, b):
    delta = a - b
    distance = np.linalg.norm(delta[..., :3, 3], axis=-1).max()
    chord = np.linalg.norm(delta[..., :3, :3], axis=(-1,-2)).max()
    angle = np.degrees(2 * np.arcsin(min(1, chord / np.sqrt(8))))
    return float(distance), float(angle)


def small(a, b, label, limit=.01):
    d, angle = errors(a, b)
    check(np.isfinite(a).all() and np.isfinite(b).all() and d < limit and angle < limit,
          f'{label} differs by {d:.6f} cm, {angle:.6f} deg')
    return round(d, 7), round(angle, 7)


def compare_pair(key, info, names, rest, stationary, advancing, objects):
    """Strip the *measured* root displacement before comparing 40 world-space poses."""
    planned = expected_motion(key, info)
    rid = names.index('root')
    reference_inverse = np.linalg.inv(rest[rid])
    base_root = stationary[:, rid] @ reference_inverse
    travel = advancing[:, rid] @ reference_inverse
    identity = np.eye(4)
    small(base_root, identity, key+' original root', .002)
    start = small(travel[0], identity, key+' first frame', .002)
    motion = small(travel, planned, key+' root trajectory', .003)
    removed = np.linalg.inv(travel)[:, None] @ advancing
    pose = small(removed, stationary, key+' root-removed playback')
    loop = small(removed[0], removed[-1], key+' root-removed loop')
    object_change = max(float(np.max(np.abs(o - o[0]))) for o in objects)
    check(object_change < .00001, key+' moves an object outside the root bone')
    end = travel[-1]
    return dict(start_error_cm=start[0], start_error_deg=start[1],
                end_blender_xyz_cm=np.round(end[:3,3], 5).tolist(),
                end_ue_yaw_deg=round(float(-np.rad2deg(np.arctan2(end[1,0], end[0,0]))), 5),
                max_armature_object_matrix_change=round(object_change, 9),
                max_root_error_cm=motion[0], max_root_error_deg=motion[1],
                max_unrooted_bone_error_cm=pose[0], max_unrooted_bone_error_deg=pose[1],
                unrooted_loop_error_cm=loop[0], unrooted_loop_error_deg=loop[1])


def rest_matrices(arm, names):
    return np.array([arm.matrix_world @ arm.data.bones[b].matrix_local for b in names])


def sample_blender(path, info, template, tree, names, fmt, rest):
    scene = bpy.context.scene
    arm, _, objects, fmt_in = load(path, True)
    check(fmt_in == fmt and hierarchy(arm) == tree, path.name+' skeleton or FBX axes differ')
    check(len(objects) == 1 and arm.parent is None, path.name+' additional parent/object')
    bind_error = small(rest_matrices(arm,names), rest, path.name+' bind', .002)
    check(abs(scene.render.fps / scene.render.fps_base - FPS) < .001, path.name+' FPS')
    action = arm.animation_data.action
    n = info['frames']
    check(np.allclose(action.frame_range[:], (0, n-1), atol=.001), path.name+' frame range')
    # The exporter can emit constant object channels. Reject any changing key values.
    for c in action.fcurves:
        if not c.data_path.startswith('pose.bones['):
            values = np.array([k.co.y for k in c.keyframe_points])
            check(len(values) and np.ptp(values) < 1.e-5, path.name+' animated object: '+c.data_path)
    # Play the take on the actual base skeleton. Object motion is tested separately.
    template.animation_data_create().action = action
    baked, world = [], []
    for t in range(n):
        scene.frame_set(t)
        world.append(np.array(template.matrix_world))
        baked.append(np.array([template.matrix_world @ template.pose.bones[b].matrix for b in names]))
    template.animation_data_clear()
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    return np.array(baked), np.array(world), bind_error


# Independent importer. Capture all bone transforms, not just the end displacement.
GDSCRIPT = r"""
extends SceneTree
func _init():
    call_deferred("sample")
func sample():
    var results = {}
    for f in OS.get_cmdline_user_args():
        var doc = FBXDocument.new()
        var state = FBXState.new()
        if doc.append_from_file(f, state) != OK:
            quit(2)
            return
        var model = doc.generate_scene(state, 30)
        get_root().add_child(model)
        var rigs=model.find_children("*","Skeleton3D",true,false)
        var players=model.find_children("*","AnimationPlayer",true,false)
        if rigs.size()!=1 or players.size()!=1 or players[0].get_animation_list().size()!=1:
            quit(3)
            return
        var rig: Skeleton3D=rigs[0]
        var player: AnimationPlayer=players[0]
        var clip=player.get_animation_list()[0]
        var seq=player.get_animation(clip)
        var n=roundi(seq.length * 30.0)+1
        var tree={}
        for j in range(rig.get_bone_count()):
            var parent=rig.get_bone_parent(j)
            tree[rig.get_bone_name(j)]=rig.get_bone_name(parent) if parent>=0 else null
        var stem=f.get_file().get_basename()
        results[stem]={"order":tree.keys(),"tree":tree,"duration":seq.length,"tracks":seq.get_track_count()}
        var output=FileAccess.open("res://"+stem+".bin",FileAccess.WRITE)
        player.play(clip)
        player.advance(0)
        for frame in range(-1,n):
            if frame>=0:
                player.seek(minf(seq.length,frame/30.0),true)
                rig.force_update_all_bone_transforms()
            put(output,rig.global_transform)
            for j in range(rig.get_bone_count()):
                var m=rig.get_bone_global_rest(j) if frame<0 else rig.get_bone_global_pose(j)
                put(output,rig.global_transform*m)
        output.close()
        model.free()
    var index_file=FileAccess.open("res://data.json",FileAccess.WRITE)
    index_file.store_string(JSON.stringify(results))
    index_file.close()
    quit()
func put(output:FileAccess,m:Transform3D):
    output.store_buffer(PackedVector3Array([m.basis.x,m.basis.y,m.basis.z,m.origin]).to_byte_array())
"""


def load_godot(folder, path, n, entries, tree, names, rest):
    row = entries[path.stem]
    check(row['tree'] == tree, path.name+' ufbx skeleton differs')
    check(abs(row['duration'] - (n-1)/FPS) < .0001 and row['tracks'] > 0, path.name+' ufbx timing')
    raw = np.fromfile(folder/(path.stem+'.bin'), dtype='<f4').reshape(n+1,len(names)+1,4,3)
    # X, Y, Z of Blender -> X, -Z, Y of Godot. Both readers use right-handed space.
    axis = np.array([[1,0,0], [0,0,-1], [0,1,0]])
    mats = np.zeros((n+1,len(names)+1,4,4))
    mats[...,3,3] = 1
    mats[...,:3,:] = axis @ raw.swapaxes(-2,-1)
    mats[...,:3,3] *= 100
    bones = mats[:, [row['order'].index(b)+1 for b in names]]
    small(bones[0], rest, path.name+' ufbx reference pose')
    return bones[1:], mats[1:,0], row['tracks']


def independent(paths, table, tree, names, rest, reports, work):
    work.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=work) as temp:
        tmp = Path(temp).resolve()
        (tmp/'project.godot').write_text('config_version=5\n[threading]\nworker_pool/max_threads=1\n')
        (tmp/'sample.gd').write_text(GDSCRIPT)
        env = dict(os.environ, **{k:str(tmp/k) for k in
                   ('XDG_CACHE_HOME','XDG_DATA_HOME','XDG_CONFIG_HOME')})
        cmd = ['godot','--headless','--single-threaded-scene','--path',str(tmp),
               '--script','sample.gd','--',*[str(p) for pair in paths.values() for p in pair]]
        subprocess.run(cmd, env=env, check=True, timeout=180)
        entries = json.loads((tmp/'data.json').read_text())
        check(len(entries)==2*len(paths), 'ufbx missing files')
        for key, (p0,p1) in paths.items():
            info = table[SOURCE + key]
            a,b = [load_godot(tmp,p,info['frames'],entries,tree,names,rest) for p in (p0,p1)]
            result = compare_pair(key,info,names,rest,a[0],b[0],(a[1],b[1]))
            result['tracks'] = b[2]
            reports[p1.stem]['ufbx'] = result
        return subprocess.check_output(['godot','--version'],text=True,env=env).strip()


def verify(base, godot, work):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = .01
    scene.render.fps = FPS
    scene.render.fps_base = 1
    ue = base/'UE5'
    rm = base/'RootMotion/Animations'
    table = json.loads((ue/'Docs/Animations.json').read_text(encoding='utf-8-sig'))
    paths = {k:(ue/'Animations'/(SOURCE+k+'.fbx'),rm/(PREFIX+k+'.fbx')) for k in DIRECTIONS}
    check(set(rm.glob('*.fbx')) == {p[1] for p in paths.values()}, 'expected eight RM clips')
    template, mesh, _, fmt = load(ue/'Mesh/SK_Saltbound.fbx',False)
    tree = hierarchy(template)
    names = list(tree)
    check(fmt[1] == AXES, 'wrong FBX coordinate system')
    check(len(tree)==40 and [k for k,v in tree.items() if v is None]==['root'],'mesh root')
    check(mesh.find_armature()==template,'base mesh not bound to skeleton')
    rest = rest_matrices(template,names)
    check(np.linalg.norm(rest[names.index('root'), :3, 3])<.001,'off-centre root')
    bpy.data.objects.remove(mesh,do_unlink=True)
    reports = {}
    for key,(p0,p1) in paths.items():
        info = table[SOURCE + key]
        check(info['loop'], key+' in-place version should loop')
        expected = expected_motion(key,info)
        a,b = [sample_blender(p,info,template,tree,names,fmt,rest) for p in (p0,p1)]
        result = compare_pair(key,info,names,rest,a[0],b[0],(a[1],b[1]))
        result['rest_error_cm'],result['rest_error_deg'] = b[2]
        reports[p1.stem] = dict(source=p0.stem,frames=info['frames'],
                                expected_end_blender_xyz_cm=expected[-1,:3,3].round(6).tolist(),
                                expected_end_ue_yaw_deg=info['yaw_deg'],blender=result)
        print(key, result, flush=True)
    out = dict(reader='Blender '+bpy.app.version_string,fbx=fmt[0],unit='cm',up='+Z',
               forward='-Y',left='+X',yaw_convention='UE, positive right',fps=FPS,
               bones=len(tree), root_bone='root',animation_count=len(reports),
               compared_with_in_place=True,all_frames_checked=True,
               frame_count=sum(d['frames'] for d in reports.values()),clips=reports)
    if godot:
        out['second_reader'] = 'Godot FBXDocument (ufbx) '+independent(
            paths,table,tree,names,rest,reports,work)
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--base',type=Path,default=BASE)
    ap.add_argument('--work',type=Path,default=BASE/'work/qa/rm')
    ap.add_argument('--godot',action='store_true')
    ap.add_argument('--report',type=Path)
    opts=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    result=verify(opts.base.resolve(),opts.godot,opts.work)
    if opts.report:
        opts.report.parent.mkdir(exist_ok=True,parents=True)
        opts.report.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print('Verified',result['animation_count'],'root-motion clips over',result['frame_count'],'frames.')
