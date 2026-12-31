"""Measure phase-matched Saltbound starts and stops in the source animation data.

Run from the project directory after building poses and bridges.
For RM playback the sampled offset is applied by the root bone. In-place
playback is equivalent only if the actor follows that exact distance curve.
FBX decoding and testing in an engine are separate from these measurements.
"""

import os
import sys

for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
sys.dont_write_bytecode = True

import argparse
import json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = next(d for d in Path(__file__).resolve().parents if (d / "src/rig.py").is_file())
sys.path.insert(0, str(ROOT / "src"))
from rig import joints
from interpolate import half_samples

FPS = 30
KEYS = ("IdleToWalk", "WalkToIdle", "IdleToRun", "RunToIdle")
BONES = joints()
NAMES = list(BONES)
H = np.array([BONES[k][0] for k in NAMES], float)
T = np.array([BONES[k][1] for k in NAMES], float)
PARENT = [NAMES.index(BONES[k][2]) if BONES[k][2] else 0 for k in NAMES]
MARKERS = (
    "pelvis",
    "spine_03",
    "head",
    "lowerarm_r",
    "hand_r",
    "talon_2_r",
    "hand_l",
    "calf_r",
    "calf_l",
    "foot_r",
    "foot_l",
)
MI = [NAMES.index(b) for b in MARKERS]
CONTACT = 0.45  # cm, maximum height at both endpoints of a slip sample


def num(x, digits=4):
    return float(round(float(x), digits)) or 0.0


def norm(x):
    return np.linalg.norm(x, axis=-1)


def vec(rotation):
    rot = Rotation.from_matrix(rotation.reshape(-1, 3, 3))
    return np.rad2deg(rot.as_rotvec()).reshape(rotation.shape[:-2] + (3,))


def angular_changes(local):
    return vec(local[1:] @ local[:-1].swapaxes(-1, -2))


def extreme(values, axis, smallest=False):
    i = int(values.argmin() if smallest else values.argmax())
    return {"value": num(values[i]), "frame": num(axis[i], 2)}


def spans(visible):
    changes = np.diff(np.r_[False, visible, False].astype(int))
    return [
        (int(a), int(b - 1))
        for a, b in zip(np.flatnonzero(changes > 0), np.flatnonzero(changes < 0))
    ]


class LoopLibrary:
    def __init__(self, work):
        clips = np.load(work / "poses.npz", allow_pickle=False)
        info = json.loads((work / "poses.json").read_text(encoding="utf-8"))
        self.poses = {key: clips[key].astype(float) for key in ("Idle", "Walk", "Run")}
        self.steps = {
            key: np.array([0.0, -info[key]["speed_cm_s"] / FPS, 0.0]) for key in self.poses
        }
        for key, seq in self.poses.items():
            assert info[key]["frames"] == len(seq) and info[key]["loop"]
            assert np.max(abs(seq[0] - seq[-1])) < 1e-4

    def frame(self, key, number):
        j = int(number) - 1
        p = self.poses[key]
        assert abs(j + 1 - number) < 1e-6
        return p[j % (len(p) - 1)]

    def reference(self, key):
        poses = self.poses[key]
        offset = np.arange(len(poses))[:, None] * self.steps[key]
        info = dict(key=key, source=key, source_frame=1, target=key, target_frame=len(poses))
        return poses, offset, info

    def join(self, key, frame, origin):
        return (
            np.stack([self.frame(key, frame + d) for d in (-1, 0, 1)]),
            origin + np.arange(-1, 2)[:, None] * self.steps[key],
        )


class Track:
    def __init__(self, skin, offset):
        self.rot = skin[..., :3]
        self.local = self.rot[:, PARENT].swapaxes(-1, -2) @ self.rot
        self.head = (self.rot @ H[..., None])[..., 0] + skin[..., 3] + offset[:, None]
        self.tip = self.head + (self.rot @ (T - H)[..., None])[..., 0]
        self.points = self.head[:, MI].copy()
        self.points[:, MARKERS.index("talon_2_r")] = self.tip[:, NAMES.index("talon_2_r")]
        self.omega = angular_changes(self.local)


def seam(clip, index, loop):
    """Test continuity at a shared endpoint against the original cyclic motion."""
    sample = 1 if index == 1 else 0
    speed = np.diff(clip.points[index - 1 : index + 2], axis=0)
    ref_speed = np.diff(loop.points, axis=0)
    residual = norm(speed[sample] - ref_speed[sample])
    omega = clip.omega[index - 1 : index + 1]
    angular = norm(omega[sample] - loop.omega[sample])
    jumps = norm(omega[1] - omega[0])
    a = np.argmax(angular)
    b = np.argmax(residual)
    j = np.argmax(jumps)
    return dict(
        max_head_or_tip_gap_cm=num(
            max(
                norm(clip.head[index] - loop.head[1]).max(),
                norm(clip.tip[index] - loop.tip[1]).max(),
            ),
            7,
        ),
        max_pose_gap_deg=num(norm(vec(clip.rot[index] @ loop.rot[1].swapaxes(-1, -2))).max(), 7),
        max_velocity_residual_cm_per_frame=dict(marker=MARKERS[b], value=num(residual[b])),
        max_local_velocity_residual_deg_per_frame=dict(bone=NAMES[a], value=num(angular[a])),
        max_local_velocity_change_deg_per_frame=dict(
            bone=NAMES[j],
            value=num(jumps[j]),
            same_phase_reference=num(norm(loop.omega[1, j] - loop.omega[0, j])),
        ),
        pelvis_forward_cm_s=[num(-v * FPS, 3) for v in speed[:, 0, 1]],
        claw_speed_cm_s=[num(v * FPS, 3) for v in norm(speed[:, MARKERS.index("talon_2_r")])],
    )


class Boots:
    def __init__(self, path):
        mesh = np.load(path, allow_pickle=False)
        self.mesh = mesh
        self.weights = mesh["G"].astype(float)
        self.vertices = mesh["P"].astype(float)
        assert mesh["names"].tolist() == NAMES
        self.parts = {}
        for side in ("r", "l"):
            ids = [NAMES.index(b + "_" + side) for b in ("foot", "ball")]
            mask = np.isin(self.weights.argmax(1), ids) & (self.vertices[:, 2] < 8.0)
            verts = self.vertices[mask]
            weights = self.weights[mask][:, ids]
            assert np.max(abs(weights.sum(1) - 1)) < 1e-5
            basis = (weights[:, :, None] * np.c_[verts, np.ones(len(verts))][:, None, :]).reshape(
                len(verts), 8
            )
            self.parts[side] = (ids, basis, verts[:, 1] > 2, verts[:, 1] < -13)

    def cloud(self, side, skin, offset):
        ids, basis, _, _ = self.parts[side]
        m = skin[:, ids].transpose(0, 2, 1, 3).reshape(-1, 8)
        xyz = (m @ basis.T).reshape(len(skin), 3, -1).transpose(0, 2, 1)
        return xyz + offset[:, None]

    def measure(self, side, skin, offset):
        _, _, heel, toe = self.parts[side]
        xyz = self.cloud(side, skin, offset)
        z = xyz[..., 2]
        full = (z[::2, heel].min(1) < CONTACT) & (z[::2, toe].min(1) < CONTACT)
        grounded = z[::2].min(1) < CONTACT
        height = z.min(1) * 10
        path = xyz[::2, :, :2]

        # Follow the same physical tread vertices. Heel and toe pivots are
        # allowed to transfer load as some vertices leave the contact band.
        def motion(stride, height):
            valid = np.maximum(z[:-stride:stride], z[stride::stride]) < height
            delta = norm(np.diff(xyz[::stride, :, :2], axis=0))
            return np.array([np.median(d[g]) if g.any() else 0.0 for d, g in zip(delta, valid)])

        slip = motion(2, CONTACT)
        slip60 = motion(1, CONTACT)
        touching = motion(1, 0.10)
        hf = np.arange(1, len(z)) * 0.5 + 1
        centers = path.mean(1)
        drift = []
        for a, b in spans(full):
            if b <= a:
                continue
            t = centers[a : b + 1]
            drift.append(norm(t[None, :] - t[:, None]).max())
        frames = np.arange(1, len(path) + 1)
        return (
            dict(
                contact_frames=[[a + 1, b + 1] for a, b in spans(grounded)],
                flat_frames=[[a + 1, b + 1] for a, b in spans(full)],
                lowest_30hz_mm=extreme(height[::2], frames, True),
                lowest_midpoint_mm=extreme(height[1::2], frames[:-1] + 0.5, True),
                peak_contact_slip_30hz_mm=extreme(10 * slip, frames[1:]),
                peak_contact_slip_60hz_mm=extreme(10 * slip60, hf),
                peak_tight_slip_60hz_mm=extreme(10 * touching, hf),
                peak_flat_drift_mm=num(10 * max(drift, default=0.0)),
            ),
            grounded,
            slip,
            height[::2],
        )


def load_bridge(folder, key):
    desc = json.loads((folder / (key + ".json")).read_text(encoding="utf8"))
    pose = np.load(folder / (key + ".npz"), allow_pickle=False)
    skin, offset = pose["skin"].astype(float), pose["offset"].astype(float)
    n = len(skin)
    assert key == desc["key"] and desc["fps"] == FPS and desc["frames"] == n
    assert desc["source"] + "To" + desc["target"] == key and desc["frame_origin"] == 1
    assert np.isfinite(skin).all() and np.isfinite(offset).all()
    assert skin.shape == (n, len(NAMES), 3, 4) and offset.shape == (n, 3)
    assert np.max(abs(skin[:, 0] - np.eye(4)[:3])) < 0.0001
    assert np.max(abs(offset[0])) < 0.0001 and np.max(abs(offset[:, [0, 2]])) < 0.0001
    assert abs(offset[-1, 1] + desc["distance_cm"]) < 0.01
    v = np.array(desc["speed_cm_s"])
    assert v.shape == (n,) and np.isfinite(v).all() and v.min() >= -0.0001
    assert np.max(abs(np.diff(offset[:, 1]) + (v[1:] + v[:-1]) / (2 * FPS))) < 0.0001
    return skin, offset, desc


def measure(loops, boots, data, trace=False):
    skin, offset, desc = data
    n = len(skin)
    f = np.arange(1, n + 1)
    key = desc["key"]
    sa, da = loops.join(desc["source"], desc["source_frame"], offset[0])
    sb, db = loops.join(desc["target"], desc["target_frame"], offset[-1])
    full = Track(np.concatenate([sa[:1], skin, sb[2:]]), np.vstack([da[:1], offset, db[2:]]))
    report = dict(
        frames=n,
        duration_s=num((n - 1) / FPS),
        distance_cm=num(-offset[-1, 1]),
        source=desc["source"],
        source_frame=desc["source_frame"],
        target=desc["target"],
        target_frame=desc["target_frame"],
        entry=seam(full, 1, Track(sa, da)),
        exit=seam(full, n, Track(sb, db)),
    )
    # The actor speed curve joins the original gait on the same two frames.
    if "speed_cm_s" in desc:
        for side, edge in (("source", 0), ("target", -1)):
            assert abs(desc["speed_cm_s"][edge] + loops.steps[desc[side]][1] * FPS) < 1e-4
    half = half_samples(skin)[:-1]
    travel = np.zeros((len(half), 3))
    travel[::2] = offset
    travel[1::2] = 0.5 * (offset[1:] + offset[:-1])
    legs = {s: boots.measure(s, half, travel) for s in "rl"}
    report["boots"] = {s: legs[s][0] for s in "rl"}
    report["flight_frames"] = [[a + 1, b + 1] for a, b in spans(~(legs["r"][1] | legs["l"][1]))]
    speeds = norm(full.omega[1:-1])
    accel = norm(np.diff(full.omega, axis=0))
    angle_max = np.unravel_index(accel.argmax(), accel.shape)
    report["largest_local_velocity_change"] = dict(
        bone=NAMES[angle_max[1]], frame=int(angle_max[0] + 1), deg_per_frame=num(accel[angle_max])
    )
    report["peak_local_deg_per_frame"] = {
        k: extreme(speeds[:, NAMES.index(k)], f[1:])
        for k in (
            "pelvis",
            "spine_03",
            "neck_01",
            "head",
            "jaw",
            "calf_r",
            "calf_l",
            "foot_r",
            "foot_l",
            "clavicle_r",
            "upperarm_r",
            "lowerarm_r",
            "hand_r",
            "talon_2_r",
            "hand_l",
            "middle_02_l",
        )
    }
    v = np.diff(full.points, axis=0)
    a = np.diff(v, axis=0)
    report["peak_velocity_change_cm_per_frame"] = {
        k: extreme(norm(a[:, m]), f) for m, k in enumerate(MARKERS)
    }
    root_v = -np.diff(offset[:, 1]) * FPS
    hip_v = -v[1:-1, 0, 1] * FPS
    report["knee_bend_range_deg"] = {}
    for side in "rl":
        hip, knee, ankle = (
            full.head[1:-1, NAMES.index(j + "_" + side)] for j in ("thigh", "calf", "foot")
        )
        a, b = knee - hip, ankle - knee
        angles = np.rad2deg(np.arccos(np.clip((a * b).sum(axis=1) / norm(a) / norm(b), -1.0, 1.0)))
        report["knee_bend_range_deg"][side] = [num(angles.min(), 2), num(angles.max(), 2)]
    report["forward"] = dict(
        root_speed_start_end_cm_s=[num(root_v[0]), num(root_v[-1])],
        root_peak_cm_s=extreme(root_v, f[1:]),
        minimum_hip_cm_s=extreme(hip_v, f[1:], True),
        maximum_hip_cm_s=extreme(hip_v, f[1:]),
        maximum_hip_speed_drop_cm_s=extreme(-np.diff(hip_v), f[1:-1]),
        pelvis_low_cm=extreme(full.points[1:-1, 0, 2], f, True),
    )
    # Remove translation to compare swing timing across the shoulder, elbow,
    # wrist, and middle talon without conflating actor speed with inertia.
    actor_points = full.points[1:-1] - offset[:, None]
    actor_v = np.diff(actor_points, axis=0)
    report["swing_peak_forward_cm_s"] = {
        k: extreme(-actor_v[:, MARKERS.index(k), 1] * FPS, f[1:])
        for k in ("spine_03", "lowerarm_r", "hand_r", "talon_2_r")
    }
    if desc["target"] == "Idle":
        stop = int(np.flatnonzero(np.asarray(desc["speed_cm_s"]) < 0.001)[0])
        point = full.points[1:-1, MARKERS.index("talon_2_r")]
        report["after_root_stop"] = dict(
            stop_frame=int(f[stop]),
            claw_forward_excursion_cm=extreme(point[stop, 1] - point[stop:, 1], f[stop:]),
            claw_travel_cm=num(norm(np.diff(point[stop:], axis=0)).sum()),
            hip_travel_cm=num(norm(np.diff(full.points[stop + 1 : -1, 0], axis=0)).sum()),
        )
    if trace:
        print(
            " Frame | root hipVy  hipX  hipZ | sole R,L mm | slip R,L mm | wristX  clawX  clawY  clawZ | largest angular delta"
        )
        for j in range(n):
            k = np.argmax(accel[j])
            line = [
                0 if j == 0 else root_v[j - 1],
                -v[j, 0, 1] * FPS,
                actor_points[j, 0, 0],
                actor_points[j, 0, 2],
            ]
            line.extend(legs[s][3][j] for s in "rl")
            line.extend(0 if j == 0 else 10 * legs[s][2][j - 1] for s in "rl")
            line.extend(
                [
                    actor_points[j, 4, 0],
                    actor_points[j, 5, 0],
                    -actor_points[j, 5, 1],
                    actor_points[j, 5, 2],
                    accel[j, k],
                ]
            )
            print(f"{j+1:4}  " + "".join(f"{x:7.1f}" for x in line) + " " + NAMES[k])
    s = max(report["boots"][side]["peak_contact_slip_30hz_mm"]["value"] for side in "rl")
    d = max(report["boots"][side]["peak_flat_drift_mm"] for side in "rl")
    lo = min(report["boots"][side]["lowest_30hz_mm"]["value"] for side in "rl")
    mid = min(report["boots"][side]["lowest_midpoint_mm"]["value"] for side in "rl")
    print(
        f"{key:<11} lowest mm {lo:+.4f} / {mid:+.4f}  slip {s:.3f} mm  flat drift {d:.3f} mm  "
        f"peak angular change {accel[angle_max]:.2f} {NAMES[angle_max[1]]} F{angle_max[0]+1}"
    )
    for cut in ("entry", "exit"):
        rec = report[cut]
        print(
            f'  {cut} gap {rec["max_head_or_tip_gap_cm"]} cm   velocity residual',
            rec["max_velocity_residual_cm_per_frame"],
            rec["max_local_velocity_residual_deg_per_frame"],
        )
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--work", type=Path, default=ROOT / "work")
    ap.add_argument("--bridges", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "work/bridge_review/MotionCheck.json")
    ap.add_argument(
        "--only",
        nargs="*",
        choices=KEYS,
        default=KEYS,
        help="With no names, check reference loops only.",
    )
    ap.add_argument("--trace", action="store_true", help="Print one line per frame")
    opt = ap.parse_args()
    loops = LoopLibrary(opt.work)
    boots = Boots(opt.work / "sculpt.npz")
    checks = dict(
        fps=FPS,
        frame_origin=1,
        forward_axis="-Y",
        source="Baked pose caches and mesh weights",
        scope="Offline simulation of in-place poses plus actor displacement or the same root displacement.",
        shared_frame="Keep the seam frame once. Entry and exit include the adjoining loop sample.",
        velocity="One-frame differences ending at the stated frame. Changes use the central frame.",
        residual="Difference from the original loop velocity on the bridge side of the shared frame.",
        markers="Bone heads in world space, except the middle talon tip. Swing values exclude root translation.",
        sole="Heights in mm. Each midpoint uses shortest-arc local quaternion interpolation at 60 Hz.",
        slip="Median XY movement of identical tread points below 4.5 mm at both ends, then maximum over intervals.",
        tight="The same measure in a narrower 1 mm band to distinguish sliding from approach or lift-off.",
        flat="Largest displacement of the lower-boot centroid during continuous heel-and-toe contact at 30 Hz.",
    )
    checks["reference_loops"] = {
        k: measure(loops, boots, loops.reference(k)) for k in ("Walk", "Run")
    }
    folder = opt.bridges or opt.work / "bridges"
    checks["transitions"] = {
        k: measure(loops, boots, load_bridge(folder, k), opt.trace) for k in opt.only
    }
    if checks["transitions"]:
        results = list(checks["transitions"].values())
        joints = [clip[side] for clip in results for side in ("entry", "exit")]
        soles = [clip["boots"][side] for clip in results for side in ("r", "l")]
        checks["summary"] = dict(
            transition_count=len(results),
            bridge_samples=sum(clip["frames"] for clip in results),
            midpoint_samples=sum(clip["frames"] - 1 for clip in results),
            shared_seams=len(joints),
            max_head_or_tip_gap_cm=max(c["max_head_or_tip_gap_cm"] for c in joints),
            max_pose_gap_deg=max(c["max_pose_gap_deg"] for c in joints),
            max_velocity_residual_cm_per_frame=max(
                c["max_velocity_residual_cm_per_frame"]["value"] for c in joints
            ),
            max_local_velocity_residual_deg_per_frame=max(
                c["max_local_velocity_residual_deg_per_frame"]["value"] for c in joints
            ),
            lowest_30hz_mm=min(s["lowest_30hz_mm"]["value"] for s in soles),
            lowest_midpoint_mm=min(s["lowest_midpoint_mm"]["value"] for s in soles),
            peak_flat_drift_mm=max(s["peak_flat_drift_mm"] for s in soles),
            peak_contact_slip_30hz_mm=max(s["peak_contact_slip_30hz_mm"]["value"] for s in soles),
            peak_contact_slip_60hz_mm=max(s["peak_contact_slip_60hz_mm"]["value"] for s in soles),
            peak_tight_slip_60hz_mm=max(s["peak_tight_slip_60hz_mm"]["value"] for s in soles),
        )
        checks = {"summary": checks.pop("summary"), **checks}
    opt.out.parent.mkdir(parents=True, exist_ok=True)
    opt.out.write_text(
        json.dumps(checks, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
