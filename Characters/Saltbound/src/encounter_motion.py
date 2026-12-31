"""Evaluate an in-place preview of several existing Saltbound clips at 30 Hz.

All local rotations are normalized shortest-path quaternion blends. The actor's
linear displacement is deliberately kept outside the model's skin matrices.
"""

from pathlib import Path
import argparse
import json
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from scipy.spatial.transform import Rotation

from rig import joints

ROOT = Path(__file__).resolve().parents[1]
FPS = 30
META = json.loads((ROOT / "work/poses.json").read_text(encoding="utf-8"))
BANK = np.load(ROOT / "work/poses.npz", allow_pickle=False)
MESH = np.load(ROOT / "work/sculpt.npz", allow_pickle=False)
DOC = ROOT / "UE5/Docs/TransitionSamples.json"
REC = json.loads(DOC.read_text(encoding="utf-8"))["transitions"]
NAMES = MESH["names"].tolist()
idx = NAMES.index
# Saltbound V2 bind-space joint heads and hierarchy in Blender cm.
BIND = {k: (head, parent) for k, (head, _, parent) in joints().items()}
H = np.array([BIND[k][0] for k in NAMES], dtype=float)
P = np.array([idx(BIND[k][1]) if BIND[k][1] else 0 for k in NAMES])
assert NAMES == list(BIND), "Expected the original Saltbound joint order"
ID = np.eye(3)


def norm(v):
    return np.linalg.norm(v, axis=-1)


def unit(v):
    return v / np.maximum(norm(v), 1.0e-8)[..., None]


def mul(r, v):
    return (r @ v[..., None])[..., 0]


def ease(u):
    return u * u * (3.0 - 2.0 * u)


def mix(a, b, w):
    return a * (1.0 - w) + b * w


def qmix(a, b, w):
    sign = np.where((a * b).sum(-1, keepdims=True) < 0, -1.0, 1.0)
    return unit(mix(a, b * sign, w))


class Clip:
    def __init__(self, name):
        self.name = name
        self.count = META[name]["frames"]
        self.loop = META[name]["loop"]
        self.speed = META[name]["speed_cm_s"]
        m = BANK[name].astype(float)
        r = m[..., :3]
        self.pelvis = mul(r[:, 1], H[1]) + m[:, 1, :, 3]
        local = r[:, P].swapaxes(-1, -2) @ r
        self.quat = (
            Rotation.from_matrix(local.reshape(-1, 3, 3)).as_quat().reshape(len(m), len(NAMES), 4)
        )

    def index(self, t):
        x = t - 1.0
        return x % (self.count - 1) if self.loop else max(0.0, min(self.count - 1.0, x))

    def sample(self, t):
        x = self.index(t)
        i = int(x)
        j = min(i + 1, self.count - 1)
        return mix(self.pelvis[i], self.pelvis[j], x - i), qmix(self.quat[i], self.quat[j], x - i)


CLIPS = {
    n: Clip(n) for n in ("Idle", "Alert", "Walk", "Run", "Swipe", "Slam", "Bite", "DeathFront")
}


class Story:
    def __init__(self):
        self.frames = []
        self.cuts = []
        self.key = "Idle"
        self.frame = 112.0
        self.distance = 0.0
        self.append()

    def append(self, to=None, to_frame=None, alpha=0.0, speed=None):
        meta = META[self.key]
        hit = next((self.key for lo, hi in meta["hits"] if lo <= self.frame < hi + 1), None)
        if speed is None:
            speed = meta["speed_cm_s"]
        self.frames.append(
            dict(
                key=self.key,
                frame=round(float(self.frame), 6),
                to=to,
                to_frame=None if to_frame is None else round(float(to_frame), 6),
                alpha=round(float(alpha), 7),
                hit=hit,
                speed=round(float(speed), 4),
                distance=round(float(self.distance), 5),
            )
        )

    def play_to(self, end, cycles=0):
        name = self.key
        c = CLIPS[name]
        start = self.frame
        d = end - self.frame
        if c.loop:
            d = d % (c.count - 1) + cycles * (c.count - 1)
        assert d >= 0
        count = round(d)
        for k in range(1, count + 1):
            self.frame = c.index(start + d * k / count) + 1
            self.distance += d / count * c.speed / FPS
            self.append(speed=d / count * c.speed)
        self.frame = float(end)

    def fade(self, to, first, B, tag=None):
        """Advance gait clips by distance and stationary clips by wall time."""
        a = CLIPS[self.key]
        b = CLIPS[to]
        start = self.frame
        base = self.distance
        self.cuts.append(
            dict(
                start=len(self.frames),
                end=len(self.frames) + B,
                source=self.key,
                target=to,
                from_frame=round(start, 5),
                to_frame=first,
                recipe=tag,
            )
        )
        self.frames.pop()
        old = a.speed
        for k in range(B + 1):
            w = ease(k / B)
            speed = mix(a.speed, b.speed, w)
            if k:
                self.distance += (speed + old) / (2 * FPS)
            old = speed
            advance = self.distance - base
            self.frame = a.index(start + (advance * FPS / a.speed if a.speed else k)) + 1
            target = b.index(first + (advance * FPS / b.speed if b.speed else k)) + 1
            if k < B:
                self.append(to, target, w, speed)
        self.key = to
        self.frame = target
        self.append()

    def transition(self, key):
        r = REC[key]
        assert self.key == r["source"]
        assert abs(self.frame - r["source_start"]) < 0.005
        self.fade(r["target"], r["target_start"], r["intervals"], key)
        assert abs(self.frame - r["target_end"]) < 0.005

    def plan(self):
        """Play in clip frames, 1-based. Close each gait loop on its duplicate endpoint."""
        self.play_to(153)
        self.fade("Alert", 1, 6)
        self.play_to(75)
        self.fade("Walk", 13, 8)
        self.play_to(63)
        self.transition("walk_run")
        self.play_to(22, cycles=1)
        self.transition("run_brake")
        self.transition("brake_Swipe")
        self.play_to(REC["Swipe_walk"]["source_start"])
        self.transition("Swipe_walk")
        self.play_to(52)
        self.transition("soft_walk_Slam")
        self.play_to(REC["Slam_walk"]["source_start"])
        self.transition("Slam_walk")
        self.play_to(52)
        self.transition("soft_walk_Bite")
        self.play_to(68)
        self.fade("DeathFront", 1, 6)
        self.play_to(CLIPS["DeathFront"].count)
        for k in range(24):
            self.append()
        return self

    def pose(self):
        qs = []
        hips = []
        offset = []
        # The massive arm and its fingers remain a little behind the trunk.
        delay = np.array(
            [
                (
                    0.072
                    if k.startswith(("claw", "talon"))
                    else (
                        0.055
                        if k == "hand_r"
                        else (
                            0.043
                            if k == "lowerarm_r"
                            else (
                                0.02
                                if k in ("upperarm_r", "hand_l")
                                else (
                                    0.035
                                    if k.endswith("_l")
                                    and k.startswith(("thumb", "index", "middle", "ring", "pinky"))
                                    else 0.0
                                )
                            )
                        )
                    )
                )
                for k in NAMES
            ]
        )[:, None]
        for row in self.frames:
            p, q = CLIPS[row["key"]].sample(row["frame"])
            if row["to"]:
                B = CLIPS[row["to"]]
                r, d = B.sample(row["to_frame"])
                w = row["alpha"]
                p = mix(p, r, w)
                q = qmix(q, d, w - 4 * w * (1 - w) * delay)
            qs.append(q)
            hips.append(p)
            offset.append([0.0, -row["distance"], 0.0])
        L = Rotation.from_quat(np.asarray(qs).reshape(-1, 4)).as_matrix().reshape(len(qs), -1, 3, 3)
        R = np.empty_like(L)
        h = np.empty_like(L[..., 0])
        R[:, 0] = ID
        h[:, 0] = 0.0
        h[:, 1] = hips
        for j in range(1, len(NAMES)):
            k = P[j]
            R[:, j] = R[:, k] @ L[:, j]
            if j > 1:
                h[:, j] = h[:, k] + mul(R[:, k], H[j] - H[k])
        return R, h, np.array(offset)

    def save(self, out, R, h, d):
        out.mkdir(parents=True, exist_ok=True)
        m = skin(R, h)
        hits = []
        for key in ["Swipe", "Slam", "Bite"]:
            use = [i + 1 for i, row in enumerate(self.frames) if row["hit"] == key]
            hits.append(dict(key=key, start=use[0], end=use[-1]))
        info = dict(
            fps=FPS,
            frame_origin=1,
            count=len(m),
            distance_cm=self.distance,
            frames=self.frames,
            hits=hits,
            transitions=self.cuts,
        )
        temp = out / "current.npz"
        np.savez(temp, skin=m.astype("f"), offset=d.astype("f"))
        temp.replace(out / "scene.npz")
        tmp = out / "current.json"
        tmp.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        tmp.replace(out / "scene.json")
        print(
            len(m), "frames", round(len(m) / FPS, 2), "seconds", round(self.distance, 2), "cm", hits
        )


def skin(R, h):
    return np.concatenate([R, (h - mul(R, H))[..., None]], axis=3)


def contact_ranges(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(int)))
    for a, b in edges.reshape(-1, 2):
        yield int(a), int(b) - 1


def tread(side, m, d):
    # Skin only the lower part of each boot. Compare identical vertices
    # through each pair of samples so heel-to-toe motion is not cancelled.
    points = MESH["P"]
    weights = MESH["G"]
    bones = [idx(k + "_" + side) for k in ("foot", "ball")]
    keep = np.isin(weights.argmax(1), bones) & (points[:, 2] < 8.0)
    p = np.c_[points[keep], np.ones(keep.sum())]
    basis = (weights[keep][:, bones, None] * p[:, None, :]).reshape(len(p), 8)
    matrices = m[:, bones].transpose(0, 2, 1, 3).reshape(-1, 8)
    return (matrices @ basis.T).reshape(len(m), 3, -1).transpose(0, 2, 1) + d[:, None]


def plant_shift(q, blending):
    n = len(q)
    z = q[..., 2]
    low = z.min(1)
    near = z - low[:, None] < 0.45
    mask = near[1:] & near[:-1]
    delta = np.diff(q[..., :2], axis=0)
    step = (delta * mask[..., None]).sum(1) / np.maximum(1, mask.sum(1))[:, None]
    trajectory = np.vstack([np.zeros(2), np.cumsum(step, axis=0)])
    correction = np.zeros((n, 3))
    last = None
    for a, b in contact_ranges(low < 0.45):
        if b <= a:
            continue
        # The most stable flat samples are the anchor. Ramp in before
        # touchdown and release in the air, without locking a swing foot.
        importance = (1.0 - blending[a : b + 1] * 0.8) * (1.0 + near[a : b + 1].sum(1) / 35.0)
        anchor = np.average(trajectory[a : b + 1], axis=0, weights=importance)
        if a == 0:
            anchor = trajectory[a]
        if b == n - 1:
            anchor = trajectory[b]
        correction[a : b + 1, :2] = anchor - trajectory[a : b + 1]
        zfix = np.where(
            (low[a : b + 1] < -0.01) | (blending[a : b + 1] > 0.0), -low[a : b + 1], 0.0
        )
        correction[a : b + 1, 2] = zfix
        if last is not None and a > last + 1:
            f = np.arange(1, a - last, dtype=float)[:, None] / (a - last)
            correction[last + 1 : a, :2] = mix(correction[last, :2], correction[a, :2], ease(f))
        last = b
    return correction


def align(a, b):
    # Minimum rotation between two limb segments, preserving their axial roll.
    v = np.cross(unit(a), unit(b))
    angle = np.arcsin(np.minimum(1.0, norm(v)))
    return Rotation.from_rotvec(unit(v) * angle[:, None]).as_matrix()


def lock_footprints(scene, R, h, d):
    """Use a two-bone solve to retain the boot pivot without changing bone lengths."""
    # Stop locking when the body has fallen out of the locomotion system.
    # The skid in DeathFront is intentional, including the trailing boot.
    n = scene.cuts[-1]["end"]
    m = skin(R[:n], h[:n])
    blend = np.array([4 * f["alpha"] * (1.0 - f["alpha"]) for f in scene.frames[:n]])
    for side in "rl":
        thigh, knee, foot, toe = [idx(k + "_" + side) for k in ("thigh", "calf", "foot", "ball")]
        delta = plant_shift(tread(side, m, d[:n]), blend)
        hip0 = h[:n, thigh]
        knee0 = h[:n, knee].copy()
        ankle0 = h[:n, foot].copy()
        ankle = ankle0 + delta
        a, b = norm(knee0 - hip0), norm(ankle0 - knee0)
        vec = ankle - hip0
        length = np.minimum(norm(vec), a + b - 0.035)
        fwd = unit(vec)
        ankle = hip0 + fwd * length[:, None]
        pole = knee0 - hip0
        lateral = unit(pole - fwd * np.sum(fwd * pole, axis=1, keepdims=True))
        projection = (a * a + length * length - b * b) / (2 * length)
        radius = np.sqrt(np.maximum(0.0, a * a - projection * projection))
        solved = hip0 + fwd * projection[:, None] + lateral * radius[:, None]
        R[:n, thigh] = align(knee0 - hip0, solved - hip0) @ R[:n, thigh]
        R[:n, knee] = align(ankle0 - knee0, ankle - solved) @ R[:n, knee]
        h[:n, knee] = solved
        h[:n, foot] = ankle
        h[:n, toe] += ankle - ankle0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "work/fall/demo")
    options = parser.parse_args()
    scene = Story().plan()
    R, h, d = scene.pose()
    lock_footprints(scene, R, h, d)
    scene.save(options.out, R, h, d)


if __name__ == "__main__":
    main()
