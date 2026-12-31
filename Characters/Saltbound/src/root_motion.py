"""Export the eight root-driven variants from the released Actions in Blender 4.3.

Run at v2/ with blender -b -t 1 Saltbound_V2.blend --python-exit-code 1 -P src/root_motion.py
Only the duplicate takes receive root curves. The original file is never saved.
"""
from pathlib import Path
import json
import math

import bpy
from mathutils import Matrix, Vector
import numpy as np

BASE = Path(__file__).resolve().parents[1]
OUTPUT = BASE / 'RootMotion'
TMP = BASE / 'work/gait/rm'
DIRECTION = {
    'Walk': (0, -1), 'Limp': (0, -1), 'Run': (0, -1), 'Backpedal': (0, 1),
    'StrafeL': (1, 0), 'StrafeR': (-1, 0), 'TurnL': (0, 0), 'TurnR': (0, 0)
}
FPS = 30
ROOT = 'pose.bones["root"].'
SCENE = bpy.context.scene
ARM = bpy.data.objects['Armature']
BONES = list(ARM.data.bones)
REST = np.array([np.array(b.matrix_local) for b in BONES])
ROOT_ID = ARM.data.bones.find('root')
ROOT_BIND = ARM.data.bones['root'].matrix_local.copy()


def root_curves(action, key, meta):
    """Transform an absolute actor delta into pose channels in root bind axes."""
    for curve in list(action.fcurves):
        if curve.data_path.startswith(ROOT):
            action.fcurves.remove(curve)
    n = meta['frames']
    direction = Vector((*DIRECTION[key], 0))
    loc, rot = [], []
    for k in range(n):
        delta = direction * (meta['speed_cm_s'] * k / FPS)
        angle = math.radians(-meta['yaw_deg'] * k / (n - 1))
        transform = Matrix.Translation(delta) @ Matrix.Rotation(angle, 4, 'Z')
        basis = ROOT_BIND.inverted() @ transform @ ROOT_BIND
        q = basis.to_quaternion()
        if rot and q.dot(rot[-1]) < 0:
            q.negate()
        loc.append(basis.to_translation())
        rot.append(q)
    for prop, channel in [('location', loc), ('rotation_quaternion', rot)]:
        for i in range(len(channel[0])):
            f = action.fcurves.new(ROOT + prop, index=i, action_group='root')
            f.keyframe_points.add(n)
            f.keyframe_points.foreach_set('co', [v for k, p in enumerate(channel, 1) for v in (k, p[i])])
            for pt in f.keyframe_points:
                pt.interpolation = 'LINEAR'
            f.update()


def prepare_export(act):
    # Match the original exporter. The key at -1 sets the FBX rest transforms
    # but is outside the sampled time range 0 .. N-1.
    act.use_cyclic = False
    act.use_frame_range = False
    for curve in act.fcurves:
        for pt in curve.keyframe_points:
            pt.co.x -= 1
        value = float(curve.data_path.endswith('scale') or
                      (curve.data_path.endswith('rotation_quaternion') and curve.array_index == 0))
        curve.keyframe_points.insert(-1, value)
        curve.update()


def export(dest, n):
    SCENE.frame_start = 0
    SCENE.frame_end = n - 1
    SCENE.frame_set(-1)
    assert np.allclose(matrices(), REST, atol=0.0002)
    result = bpy.ops.export_scene.fbx(
        filepath=str(dest), use_selection=True, object_types={'ARMATURE'},
        global_scale=1., apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE',
        axis_forward='-Y', axis_up='Z', bake_space_transform=False, add_leaf_bones=False,
        use_armature_deform_only=False, mesh_smooth_type='FACE', use_tspace=True,
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
        bake_anim_step=1., bake_anim_simplify_factor=0., path_mode='STRIP',
        embed_textures=False, use_mesh_modifiers=True)
    assert 'FINISHED' in result


def matrices():
    assert np.array_equal(np.array(ARM.matrix_world), np.eye(4))
    return np.array([np.array(ARM.pose.bones[b.name].matrix) for b in BONES])


def samples(action, start, n):
    ARM.animation_data.action = None
    # Original Actions have no root translation channel. Clear the previous
    # take's last position before assigning an unkeyed location.
    ARM.pose.bones['root'].matrix_basis = Matrix.Identity(4)
    ARM.animation_data.action = action
    frames = []
    for i in range(start, start + n):
        SCENE.frame_set(i)
        frames.append(matrices())
    return np.array(frames)


def tread(mesh, side):
    """Bind-space tread vertices with all their skinning weights."""
    ids = {ARM.data.bones.find(k + '_' + side) for k in ('foot', 'ball')}
    groups = [ARM.data.bones.find(g.name) for g in mesh.vertex_groups]
    xyz, weights = [], []
    for vert in mesh.data.vertices:
        if vert.co.z >= 8 or groups[max(vert.groups, key=lambda g: g.weight).group] not in ids:
            continue
        xyz.append([*vert.co, 1.])
        row = np.zeros(len(BONES))
        for g in vert.groups:
            row[groups[g.group]] = g.weight
        weights.append(row)
    w = np.asarray(weights)
    assert np.allclose(w.sum(1), 1)
    p = np.asarray(xyz)
    return (w[:, :, None] * p[:, None, :]).reshape(len(p), -1), p[:, 1]


def max_norm(a):
    return float(np.linalg.norm(a, axis=-1).max())


def flat_shift(mats, shoe):
    # Same test as inspect_moves.Motion.shoe. Toe-only dragging and heel
    # rockers do not count as flat support. Also measure the full excursion.
    basis, y = shoe
    cloud = (mats[:, :, :3].transpose(0, 2, 1, 3).reshape(-1, basis.shape[1])
             @ basis.T).reshape(len(mats), 3, -1)
    z = cloud[:, 2]
    flat = (z[:, y > 2].min(1) < .45) & (z[:, y < -13].min(1) < .45)
    xy = cloud[:, :2].mean(2)
    edges = np.flatnonzero(np.diff(np.r_[0, flat, 0]))
    runs = [(a, b) for a, b in edges.reshape(-1, 2) if b - a >= 3]
    return max((max_norm(xy[a:b] - xy[a]) for a, b in runs), default=0.), len(runs)


def verify(key, meta, reference, baked, shoes):
    """Compare every world-space bone against the original after root removal."""
    n = len(baked)
    relative = baked[:, ROOT_ID] @ np.linalg.inv(REST[ROOT_ID])
    assert np.allclose(relative[0], np.eye(4), atol=1.e-6)
    duration = (n - 1) / FPS
    times = np.linspace(0, duration, n)
    end = np.r_[DIRECTION[key], 0] * float(meta['speed_cm_s']) * duration
    expect = np.outer(times / duration, end)
    translation_error = max_norm(relative[:, :3, 3] - expect)
    angle = np.degrees(np.unwrap(np.arctan2(relative[:, 1, 0], relative[:, 0, 0])))
    yaw_error = float(np.max(np.abs(angle + np.linspace(0, meta['yaw_deg'], n))))
    assert np.allclose(relative[:, :, 2], [0, 0, 1, 0], atol=1.e-6)
    stripped = np.linalg.inv(relative)[:, None] @ baked
    pose_error = max_norm(stripped[:, :, :3, 3] - reference[:, :, :3, 3])
    seam = max_norm(stripped[-1, :, :3, 3] - stripped[0, :, :3, 3])
    orientation = stripped[:, :, :3, :3]
    rotation_error = float(np.max(np.abs(orientation - reference[:, :, :3, :3])))
    seam_rotation = float(np.max(np.abs(orientation[-1] - orientation[0])))
    skin = baked @ np.linalg.inv(REST)
    shifts = [flat_shift(skin, shoe) for shoe in shoes]
    drift = max(v for v, _ in shifts)
    assert max(translation_error, pose_error, seam) < .001
    assert max(yaw_error, rotation_error, seam_rotation) < .0001
    assert drift < .2 and sum(k for _, k in shifts) > 0
    stats = dict(root_path_error_cm=translation_error, root_yaw_error_deg=yaw_error,
                 stripped_pose_error_cm=pose_error, stripped_seam_error_cm=seam,
                 rotation_matrix_abs_error=rotation_error, seam_rotation_matrix_abs_error=seam_rotation,
                 flat_stance_max_excursion_cm=drift, flat_stance_count=sum(k for _, k in shifts))
    print(key, end.tolist(), 'yaw', angle[-1], stats, flush=True)
    return dict(frames=n, duration_s=round(duration, 8), loop=True, steps=meta['steps'],
                speed_cm_s=meta['speed_cm_s'], yaw_deg=meta['yaw_deg'],
                blender_translation_cm=end.round(8).tolist(), blender_yaw_deg=-meta['yaw_deg'],
                actor_forward_right_cm=(-end[[1, 0]] + 0.).round(8).tolist(),
                qa={k: round(v, 9) for k, v in stats.items()})


def main():
    assert Path(bpy.data.filepath).resolve() == BASE / 'Saltbound_V2.blend'
    assert SCENE.render.fps == FPS and SCENE.render.fps_base == 1.
    assert abs(SCENE.unit_settings.scale_length - .01) < 1.e-8
    assert [b.name for b in BONES if b.parent is None] == ['root'] and len(BONES) == 40
    assert ARM.pose.bones['root'].rotation_mode == 'QUATERNION'
    assert not ARM.animation_data.nla_tracks
    source = json.loads((BASE / 'UE5/Docs/Animations.json').read_text(encoding='utf-8'))
    mesh = bpy.data.objects['SK_Saltbound']
    shoes = [tread(mesh, side) for side in 'rl']
    bpy.ops.object.select_all(action='DESELECT')
    mesh.hide_set(True)
    ARM.select_set(True)
    bpy.context.view_layer.objects.active = ARM
    TMP.mkdir(parents=True, exist_ok=True)
    clips = {}
    for key in DIRECTION:
        name = 'AS_Saltbound_' + key
        meta = source[name]
        src = bpy.data.actions[name]
        n = meta['frames']
        assert meta['loop'] and not meta['hits'] and tuple(src.frame_range) == (1., n)
        assert all(f.data_path.startswith('pose.bones[') for f in src.fcurves)
        ref = samples(src, 1, n)
        action = src.copy()
        action.name = 'AS_Saltbound_RM_' + key
        action.use_fake_user = False
        root_curves(action, key, meta)
        prepare_export(action)
        motion = samples(action, 0, n)
        clips[action.name] = dict(source=name, label=meta['label'],
                                  **verify(key, meta, ref, motion, shoes))
        export(TMP / (action.name + '.fbx'), n)
        ARM.animation_data.action = None
        bpy.data.actions.remove(action)
    manifest = dict(fps=FPS, frame_origin=1, root_bone='root', units='cm',
                    blender_axes='forward -Y, left +X, up +Z',
                    yaw_deg_convention='Actor yaw, positive right',
                    qa_basis='Blender sampled duplicate Actions before FBX export, root removed for pose and seam checks',
                    flat_stance='Heel and toe within 0.45 cm for at least three samples. Max XY tread-centre excursion from first flat sample.',
                    clips=clips)
    (TMP / 'RootMotion.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n',
                                         encoding='utf-8')
    (OUTPUT / 'Animations').mkdir(parents=True, exist_ok=True)
    (OUTPUT / 'Docs').mkdir(exist_ok=True)
    for name in clips:
        filename = name + '.fbx'
        (TMP / filename).replace(OUTPUT / 'Animations' / filename)
    (TMP / 'RootMotion.json').replace(OUTPUT / 'Docs/RootMotion.json')


if __name__ == '__main__':
    main()
