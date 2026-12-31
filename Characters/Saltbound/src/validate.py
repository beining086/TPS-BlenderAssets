"""Read back Saltbound in a clean Blender process.

blender -b --factory-startup --python-exit-code 1 -P src/validate.py -- UE5 --full --report work/check.json

Optional --poses work/poses.npz compares the round-trip with the baked animation data.
Optional --legacy ../UE5/Mesh/SK_Saltbound.fbx plays each take on the original V1 rig as well.

This checks interchange files, not an Unreal Editor session. Units are cm.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from io_scene_fbx import parse_fbx


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(path, animated):
    fbx, version = parse_fbx.parse(str(path))
    groups = {group.id: group.elems for group in fbx.elems}
    settings = {prop.props[0]: prop.props[-1]
                for elem in groups[b'GlobalSettings'] if elem.id == b'Properties70'
                for prop in elem.elems if prop.id == b'P'}
    axes = tuple(settings[key] for key in (b'UpAxis', b'UpAxisSign', b'FrontAxis',
                                           b'FrontAxisSign', b'CoordAxis', b'CoordAxisSign'))
    takes = sum(o.id == b'AnimationStack' for o in groups[b'Objects'])
    check(settings[b'UnitScaleFactor'] == 1.0, f'{path.name}: expected centimeters')
    check(axes[:2] == (2, 1), f'{path.name}: expected Z up')
    check(takes == int(animated), f'{path.name}: found {takes} takes')
    for geom in (o for o in groups[b'Objects'] if o.id == b'Geometry'):
        # Blender may silently remove duplicates on import. Inspect the actual index data.
        fields = {e.id: e.props for e in geom.elems}
        verts = np.array(fields[b'Vertices'][0]).reshape(-1, 3)
        raw = np.array(fields[b'PolygonVertexIndex'][0]).reshape(-1, 3)
        check(np.all(raw[:, 2] < 0) and np.all(raw[:, :2] >= 0), f'{path.name}: non-triangle')
        f = np.where(raw < 0, -1 - raw, raw)
        check(len(np.unique(np.sort(f, axis=1), axis=0)) == len(f), f'{path.name}: duplicate face')
        a, b, c = verts[f].transpose(1, 0, 2)
        check(np.linalg.norm(np.cross(b-a, c-a), axis=1).min() > 1.e-10, f'{path.name}: zero area')
    del fbx, groups
    before = set(bpy.data.objects)
    status = bpy.ops.import_scene.fbx(filepath=str(path), global_scale=1.0, use_image_search=False,
                                      anim_offset=0.0, ignore_leaf_bones=False, use_anim=True)
    check('FINISHED' in status, f'{path.name}: cannot import')
    added = set(bpy.data.objects) - before
    arms = [o for o in added if o.type == 'ARMATURE']
    meshes = [o for o in added if o.type == 'MESH']
    check(len(arms) == 1 and len(meshes) == int(not animated), f'{path.name}: bad object counts')
    return arms[0], (meshes[0] if meshes else None), added, (version, axes)


def hierarchy(arm):
    return {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones}


def coordinates(obj):
    data = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get('co', data.ravel())
    transform = np.array(obj.matrix_world, dtype=np.float32)
    return data @ transform[:3, :3].T + transform[:3, 3]


def inspect_skin(arm, mesh):
    parents = hierarchy(arm)
    check([k for k, v in parents.items() if v is None] == ['root'], 'expected single root bone')
    check(mesh.find_armature() == arm, 'mesh is not bound to the armature')
    check(len(mesh.material_slots) == 1, 'expected a single material slot')
    check(np.allclose(arm.scale[:], 1, atol=0.0001), 'nonunit armature scale')
    check(np.linalg.norm(arm.matrix_world @ arm.data.bones['root'].head_local) < .01,
          'root must be at origin')
    xyz = coordinates(mesh)
    check(np.isfinite(xyz).all(), 'nonfinite mesh positions')
    low, high = xyz[:, 2].min(), xyz[:, 2].max()
    check(150 < high - low < 260, 'unexpected mesh height in centimeters')
    check(mesh.data.uv_layers.active, 'no UV map')
    uv = np.empty(len(mesh.data.loops) * 2, dtype=np.float32)
    mesh.data.uv_layers.active.data.foreach_get('uv', uv)
    check(np.isfinite(uv).all() and np.ptp(uv) > 0.001, 'invalid UVs')
    groups = {group.index for group in mesh.vertex_groups if group.name in parents}
    max_weight_error = 0.0
    max_count = 0
    for vert in mesh.data.vertices:
        weights = [g.weight for g in vert.groups if g.group in groups and g.weight > 0.0]
        check(0 < len(weights) <= 4, f'{vert.index}: expected 1-4 influences')
        max_count = max(max_count, len(weights))
        max_weight_error = max(max_weight_error, abs(sum(weights) - 1))
    check(max_weight_error < 0.001, f'weight sum error {max_weight_error}')
    return dict(vertices=len(xyz), triangles=len(mesh.data.loop_triangles), bones=len(parents),
                roots=['root'], height_cm=round(float(high-low), 3), foot_plane_cm=round(float(low), 3),
                max_influences=max_count, max_weight_sum_error=max_weight_error,
                uv_min_max=[float(uv.min()), float(uv.max())], material_slots=1)


def inspect_clip(path, meta, template, mesh, fmt, full, poses, source_order, legacy):
    arm, _, added, afmt = load(path, True)
    check(fmt == afmt and hierarchy(arm) == hierarchy(template), 'inconsistent axes or bone tree')
    # On standalone FBX export Blender stores the current pose as the default
    # joint transforms. A clip can share names yet import with the wrong rest pose.
    rest = np.array([b.matrix_local for b in template.data.bones])
    incoming = np.array([arm.data.bones[b.name].matrix_local for b in template.data.bones])
    gap = float(np.linalg.norm((rest - incoming)[:, :3, 3], axis=-1).max())
    check(gap < .002 and np.max(np.abs(rest[:, :3, :3] - incoming[:, :3, :3])) < .0001,
          f'rest pose changed: maximum joint offset {gap:.5f} cm')
    check(arm.animation_data and arm.animation_data.action, 'no animation')
    action = arm.animation_data.action
    scene = bpy.context.scene
    check(abs(scene.render.fps / scene.render.fps_base - 30) < .001, 'expected 30 FPS')
    lo, hi = [round(x) for x in action.frame_range]
    check(hi > lo and hi-lo+1 == meta['frames'], f'unexpected clip range {lo}..{hi}')
    for a, b in meta['hits']:
        check(1 <= a <= b <= meta['frames'], 'invalid hit interval')
    for frame, side in meta['steps']:
        check(1 <= frame <= meta['frames'] and side in ('r', 'l'), 'invalid footstep')
    # Play the standalone action directly on the imported mesh's original rig.
    template.animation_data_create().action = action
    if legacy:
        old_arm, old_mesh = legacy
        old_arm.animation_data_create().action = action
        old_bones = [old_arm.pose.bones[b.name] for b in template.pose.bones]
        old_matrices, old_errors = [], []
    times = set(range(lo, hi + 1)) if full else set(round(t) for t in np.linspace(lo, hi, 9))
    times.update(lo + v - 1 for hit in meta['hits'] for v in hit)
    matrices = []
    floors = []
    heights = []
    for t in sorted(times):
        scene.frame_set(t)
        matrices.append(np.array([template.matrix_world @ bone.matrix for bone in template.pose.bones]))
        xyz = coordinates(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        check(np.isfinite(xyz).all(), f'nonfinite deformation at {t}')
        if legacy:
            old_matrices.append(np.array([old_arm.matrix_world @ bone.matrix for bone in old_bones]))
            old_xyz = coordinates(old_mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            old_errors.append(float(np.linalg.norm(old_xyz - xyz, axis=1).max()))
        floors.append(float(xyz[:, 2].min()))
        heights.append(float(xyz[:, 2].max()))
    matrices = np.array(matrices)
    check(np.isfinite(matrices).all(), 'bad pose transforms')
    root = matrices[:, template.pose.bones.find('root')]
    check(np.max(np.abs(root - root[0])) < .001, 'root moves in an in-place clip')
    displacement = np.linalg.norm(matrices[:, :, :3, 3] - matrices[0, :, :3, 3], axis=-1)
    check(displacement.max() > .1, 'animation produced no movement')
    closure = float(displacement[-1].max())
    if meta['loop']:
        check(closure < .05 and np.max(np.abs(matrices[0, :, :3, :3] - matrices[-1, :, :3, :3])) < .001,
              f'loop endpoints differ by {closure:.4f} cm')
    template.animation_data_clear()
    if legacy:
        old_arm.animation_data_clear()
        old_gap = float(np.max(np.abs(matrices - np.array(old_matrices))))
        check(old_gap < .002 and np.isfinite(old_errors).all() and max(old_errors) < .01,
              f'V1 playback mismatch: {old_gap:.6f} joint transform or {max(old_errors):.6f} cm mesh')
    for obj in added:
        bpy.data.objects.remove(obj, do_unlink=True)
    summary = dict(frames=hi-lo+1, samples=len(times), loop=bool(meta['loop']),
                   rest_max_bone_gap_cm=round(gap, 6),
                   loop_max_bone_gap_cm=round(closure, 5) if meta['loop'] else None,
                   lowest_vertex_cm=round(min(floors), 3),
                   lowest_frame=sorted(times)[int(np.argmin(floors))] - lo + 1,
                   end_top_cm=round(heights[-1], 3))
    if legacy:
        summary['v1_max_vertex_delta_cm'] = round(max(old_errors), 6)
    if poses is not None:
        short = path.stem.removeprefix('AS_Saltbound_')
        samples = poses[short][np.array(sorted(times)) - lo][:, source_order].astype(float)
        # The source contains skin matrices. Transform the imported rest joint frames
        # to compare translations at each joint rather than at the model origin.
        expected = samples @ rest
        delta = matrices[:, :, :3, :] - expected
        dist = float(np.linalg.norm(delta[:, :, :, 3], axis=-1).max())
        chord = np.linalg.norm(delta[:, :, :, :3], axis=(-1, -2)).max()
        angle = float(np.rad2deg(2 * np.arcsin(min(1, chord / np.sqrt(8)))))
        check(dist < .05 and angle < .05,
              f'motion differs from source by {dist:.6f} cm or {angle:.6f} degrees')
        summary['max_joint_position_error_cm'] = round(dist, 6)
        summary['max_joint_rotation_error_deg'] = round(angle, 6)
    return summary


def run(src, full=False, poses_path=None, legacy_path=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = .01
    scene.render.fps = 30
    scene.render.fps_base = 1.0
    info = json.loads((src / 'Docs/Animations.json').read_text(encoding='utf-8-sig'))
    clips = sorted((src / 'Animations').glob('AS_Saltbound_*.fbx'))
    check(clips and set(info) == {p.stem for p in clips}, 'files differ from Animations.json')
    arm, mesh, _, fmt = load(src / 'Mesh/SK_Saltbound.fbx', False)
    poses, source_order = None, None
    if poses_path:
        poses = np.load(poses_path)
        names = list(np.load(poses_path.with_name('sculpt.npz'))['names'])
        source_order = [names.index(b.name) for b in arm.pose.bones]
    skin = inspect_skin(arm, mesh)
    print('Skin', skin, flush=True)
    legacy = None
    if legacy_path:
        old_arm, old_mesh, _, old_fmt = load(legacy_path.resolve(), False)
        check(old_fmt == fmt and hierarchy(arm) == hierarchy(old_arm), 'V1 bone tree or axes differ')
        check(all(np.allclose(b.matrix_local, old_arm.data.bones[b.name].matrix_local, atol=.002)
                  for b in arm.data.bones), 'V1 reference pose differs')
        check(np.allclose(coordinates(old_mesh), coordinates(mesh), atol=.001), 'V1 mesh differs')
        legacy = (old_arm, old_mesh)
    lods = {}
    count = skin['triangles']
    for path in sorted((src / 'Optional_LODs').glob('SK_Saltbound_LOD*.fbx')):
        rig, level, objects, axes = load(path, False)
        check(axes == fmt and hierarchy(rig) == hierarchy(arm), f'{path.name}: inconsistent rig')
        check(all(np.allclose(b.matrix_local, rig.data.bones[b.name].matrix_local, atol=.002)
                  for b in arm.data.bones), f'{path.name}: inconsistent reference pose')
        metrics = inspect_skin(rig, level)
        check(metrics['triangles'] < count, f'{path.name}: no triangle count reduction')
        count = metrics['triangles']
        lods[path.stem] = metrics
        print(path.stem, metrics, flush=True)
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    textures = {}
    for kind in ('BaseColor', 'Normal', 'ORM'):
        image = bpy.data.images.load(str(src / 'Textures' / f'T_Saltbound_{kind}.png'))
        check(image.size[0] > 0 and image.size[1] > 0 and image.has_data, f'bad {kind}')
        textures[kind] = list(image.size)
        bpy.data.images.remove(image)
    results = {}
    for path in clips:
        try:
            results[path.stem] = inspect_clip(
                path, info[path.stem], arm, mesh, fmt, full, poses, source_order, legacy)
        except Exception as exc:
            raise ValueError(f'{path.name}: {exc}') from exc
        print(path.stem, results[path.stem], flush=True)
    if 'AS_Saltbound_DeathFront' in results:
        check(results['AS_Saltbound_DeathFront']['end_top_cm'] < 65,
              'death clip did not finish on the floor')
    return dict(reader='Blender ' + bpy.app.version_string, fbx=fmt[0], unit='cm', up='+Z',
                all_frames_checked=full, compared_with_pose_cache=poses is not None,
                compared_with_v1=legacy is not None,
                frame_count=sum(v['frames'] for v in results.values()),
                mesh=skin, optional_lods=lods, textures=textures,
                animation_count=len(results), fps=30, clips=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('src', type=Path, nargs='?', default=Path(__file__).resolve().parents[1] / 'UE5')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--poses', type=Path, help='pose cache with a sibling sculpt.npz')
    parser.add_argument('--legacy', type=Path, help='also play each animation on the V1 skeletal mesh')
    parser.add_argument('--full', action='store_true', help='skin every exported frame')
    opt = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    result = run(opt.src.resolve(), full=opt.full, poses_path=opt.poses, legacy_path=opt.legacy)
    if opt.report:
        opt.report.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print('Readback passed:', result['animation_count'], 'files matched mesh skeleton.')
