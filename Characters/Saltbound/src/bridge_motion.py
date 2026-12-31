"""Saltbound start / stop studies. Run from v2/ with Python and NumPy/SciPy.

All measurements are in cm. frame 1 and the last frame duplicate the given
source/target samples exactly. Pose matrices do not include actor travel.
"""

import os, sys, json
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path("src").resolve()))
import numpy as np
from scipy.spatial.transform import Rotation
from encounter_motion import (
    BANK,
    META,
    CLIPS,
    FPS,
    NAMES,
    H as H_BIND,
    P,
    ID,
    idx,
    mix,
    qmix,
    mul,
    norm,
    unit,
    align,
    tread,
    skin,
    contact_ranges,
)
from scipy.interpolate import PchipInterpolator, CubicHermiteSpline

OUT = Path("work/bridges")
# Key, source sample, target sample, frame count, start/end of the speed ramp.
PLANS = {
    "IdleToWalk": (34, 30, 29, 3, 19),
    "WalkToIdle": (43, 48, 31, 8, 26),
    "IdleToRun": (33, 21, 25, 4, 21),
    "RunToIdle": (20, 53, 30, 3, 19),
}


def ramp(t, a, b):
    u = np.clip((t - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def hump(t, a, m, b):
    return ramp(t, a, m) - ramp(t, m, b)


def pose(hips, q):
    R = np.empty((*q.shape[:2], 3, 3))
    h = np.empty((*q.shape[:2], 3))
    local = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(R.shape)
    R[:, 0] = ID
    h[:, 0] = 0
    h[:, 1] = hips
    for j in range(1, len(P)):
        R[:, j] = R[:, P[j]] @ local[:, j]
        if j > 1:
            h[:, j] = h[:, P[j]] + mul(R[:, P[j]], H_BIND[j] - H_BIND[P[j]])
    return R, h


def local(frames):
    R = frames[..., :3].astype(float)
    hips = mul(R[:, 1], H_BIND[1]) + frames[:, 1, :, 3]
    q = Rotation.from_matrix((R[:, P].swapaxes(-1, -2) @ R).reshape(-1, 3, 3)).as_quat()
    return hips, q.reshape(len(R), -1, 4)


def leg(side, R, h, target):
    i, j, k, l = [idx(name + "_" + side) for name in ("thigh", "calf", "foot", "ball")]
    hip = h[:, i]
    knee = h[:, j].copy()
    boot = h[:, k].copy()
    a, b = norm(knee - hip), norm(boot - knee)
    axis = unit(target - hip)
    length = norm(target - hip)
    exceed = length - (a + b - 0.035)
    length = np.minimum(length, a + b - 0.035)
    pole = knee - hip
    lat = unit(pole - axis * (axis * pole).sum(1)[:, None])
    proj = (a * a + length * length - b * b) / (2 * length)
    solved = hip + axis * proj[:, None] + lat * np.sqrt(np.maximum(0, a * a - proj * proj))[:, None]
    ankle = hip + axis * length[:, None]
    R[:, i] = align(knee - hip, solved - hip) @ R[:, i]
    R[:, j] = align(boot - knee, ankle - solved) @ R[:, j]
    h[:, j] = solved
    h[:, k] = ankle
    h[:, l] += ankle - boot
    return exceed


def pin(xyz, distance):
    """Integrate tread motion at the heel, sole and toe of each print.

    The instantaneous pivot changes with foot pitch. Release and acquire
    footprint constraints in the air, retaining both exact end poses.
    """
    z = xyz[..., 2]
    near = z - z.min(1)[:, None] < 0.45
    mask = near[1:] & near[:-1]
    delta = np.diff(xyz[..., :2], axis=0)
    # When contact moves sharply across the tread use its nearest common point.
    for i in np.flatnonzero(~mask.any(1)):
        mask[i, (z[i] + z[i + 1]).argmin()] = True
    shift = (delta * mask[..., None]).sum(1) / mask.sum(1)[:, None]
    track = np.vstack([np.zeros(2), np.cumsum(shift, axis=0)])
    corr = np.zeros((len(z), 2))
    t = np.arange(len(z))
    prev = 0
    for a, b in contact_ranges(distance < 0.45):
        if a == 0:
            anchor = track[a]
        elif b == len(z) - 1:
            anchor = track[b]
        else:
            w = near[a : b + 1].sum(1) ** 2
            anchor = np.average(track[a : b + 1], axis=0, weights=w)
        corr[a : b + 1] = anchor - track[a : b + 1]
        if a > prev + 1:
            corr[prev + 1 : a] = mix(corr[prev], corr[a], ramp(t[prev + 1 : a, None], prev, a))
        prev = b
    if prev + 1 < len(z):
        corr[prev + 1 :] = corr[prev] * (1 - ramp(t[prev + 1 :, None], prev, len(z) - 2))
    return corr


def rotate(x, y, z):
    return Rotation.from_euler(
        "xyz", np.stack(np.broadcast_arrays(x, y, z), axis=-1), degrees=True
    ).as_matrix()


def sample(key, times):
    pos, qs = zip(*(CLIPS[key].sample(float(t)) for t in times))
    return np.array(pos), np.array(qs)


def delays(name):
    if name.startswith("talon"):
        return 3.1
    if name.startswith("claw"):
        return 2.7
    if name == "hand_r":
        return 2.2
    if name == "lowerarm_r":
        return 1.65
    if name == "upperarm_r":
        return 1.0
    if name == "clavicle_r":
        return 0.45
    if name == "head":
        return -1.7
    if name == "neck_01":
        return -1.1
    if name in ("jaw", "hand_l"):
        return -0.4
    if name.startswith(("index", "thumb", "pinky", "ring", "middle")):
        return 0.9
    if name.endswith("_l") and "arm" in name:
        return -0.9
    return 0.0


class Study:
    def __init__(self, key):
        self.key = key
        self.src, self.dst = key.split("To")
        self.a, self.b, n, start, end = PLANS[key]
        self.stop = self.dst == "Idle"
        self.run = "Run" in key
        gait = "Run" if self.run else "Walk"
        t = self.t = np.arange(1, n + 1, dtype=float)
        vmax = META[gait]["speed_cm_s"]
        v = ramp(t, start, end)
        self.speed = vmax * (1 - v if self.stop else v)
        dist = np.cumsum(np.r_[0, self.speed[1:] + self.speed[:-1]]) / (2 * FPS)
        self.offset = np.zeros((n, 3))
        self.offset[:, 1] = -dist
        phase = self.phase = (
            self.a + dist * FPS / vmax if self.stop else self.b + (dist - dist[-1]) * FPS / vmax
        )
        idle = self.b + t - n if self.stop else self.a + t - 1
        self.ih, self.iq = sample("Idle", idle)
        self.gh, self.gq = sample(gait, phase)
        self.ir, self.ip = pose(self.ih, self.iq)
        self.gr, self.gp = pose(self.gh, self.gq)
        self.go = skin(self.gr, self.gp)
        self.steps = []

    def body(self):
        t = self.t
        H = lambda a, m, b: hump(t, a, m, b)
        if self.key == "IdleToWalk":
            # Crouch, let the right shoulder sink first, leave the claw behind.
            start, end = 3, 21
            dx = -4.3 * H(2, 9, 18)
            dy = 1.3 * H(2, 6, 12) - 1.5 * H(7, 13, 21)
            dz = -3.2 * H(2, 9, 17) - 1.8 * H(13, 17, 23)
            lean = 4.4 * H(3, 10, 21)
            roll = -2.6 * H(2, 8, 16)
        elif self.key == "IdleToRun":
            start, end = 3, 17
            dx = -5 * H(2, 9, 16)
            dy = 2 * H(2, 6, 11) - 4.2 * H(6, 12, 19)
            dz = -7.7 * H(2, 8, 15) - 2.4 * H(13, 17, 21)
            lean = 8.3 * H(3, 11, 19)
            roll = -3.8 * H(3, 8, 16)
        elif self.key == "WalkToIdle":
            start, end = 6, 24
            dx = 3.7 * H(12, 19, 27)
            dy = -2.0 * H(10, 17, 26) + 0.75 * H(18, 24, 30)
            dz = -3.1 * H(11, 18, 24) - 1.5 * H(21, 25, 30)
            lean = 3.5 * H(10, 18, 24) - 2.6 * H(19, 24, 30)
            roll = 2.4 * H(13, 20, 26)
        else:
            start, end = 6, 23
            dx = 6.1 * H(8, 15, 24)
            dy = 3.7 * H(4, 9, 16) - 3.1 * H(10, 16, 25)
            dz = -3.6 * H(3, 7, 12) - 6.4 * H(9, 14, 20) - 2.6 * H(18, 22, 28)
            lean = -4.7 * H(3, 8, 13) + 8.0 * H(9, 15, 23) - 3 * H(17, 22, 28)
            roll = 3.1 * H(9, 16, 24)
        shifted = t[:, None] - np.array([delays(k) for k in NAMES])
        w = ramp(shifted, start, end)
        if self.stop:
            w = 1 - w
        q = qmix(self.iq, self.gq, w[:, :, None])
        hips = mix(self.ih, self.gh, w[:, 1:2]) + np.stack([dx, dy, dz], axis=1)
        for bone, k in [
            ("spine_01", 0.52),
            ("spine_02", 0.48),
            ("neck_01", -0.43),
            ("head", -0.39),
        ]:
            q[:, idx(bone)] = (
                Rotation.from_matrix(rotate(lean * k, roll * k, 0))
                * Rotation.from_quat(q[:, idx(bone)])
            ).as_quat()
        self.follow(q)
        return pose(hips, q)

    def follow(self, q):
        # Local overlays. The neck lengthens before the feet move. Let the
        # weight in the wrist keep turning after the stance has arrested it.
        t = self.t

        def arc(a, m, b, lag=0.0):
            return hump(t - lag, a, m, b)

        def shift(name, x=0.0, y=0.0, z=0.0):
            i = idx(name)
            q[:, i] = (
                Rotation.from_quat(q[:, i]) * Rotation.from_matrix(rotate(x, y, z))
            ).as_quat()

        if not self.stop:
            k = 1.0 if self.run else 0.63
            aim = arc(2, 7, 14)
            lean = arc(3, 9, 16)
            down = arc(8, 13, 18)
            shift("neck_01", k * (5.4 * lean - 2 * down), 0.0, -3.7 * k * aim)
            shift("head", k * (-10 * aim - 4 * lean + 5.1 * down), -3.4 * k * aim, -2.3 * k * aim)
            shift("jaw", k * (6.7 * arc(3, 9, 16) - 2.0 * arc(11, 15, 20)))
            catch = arc(3, 8, 14)
            shift("clavicle_l", 0, -2 * k * catch, -4 * k * catch)
            shift("lowerarm_l", -5.2 * k * catch, 0, 3.0 * k * down)
            shift("hand_l", k * (6 * arc(3, 9, 14) - 6 * arc(9, 14, 18)), 0, -4 * k * lean)
            for i, f in enumerate(("thumb", "index", "middle", "ring", "pinky")):
                lag = 0.62 * i
                squeeze = arc(5, 10, 16, lag) - 0.46 * arc(11, 15, 19, lag)
                amount = k * squeeze
                shift(f + "_01_l", 0, (-5.0 if i == 0 else 7.8) * amount)
                shift(
                    f + "_02_l",
                    0,
                    (-6.0 if i == 0 else 12.4)
                    * k
                    * (arc(5, 10, 16, lag + 0.9) - 0.41 * arc(11, 15, 19, lag + 0.9)),
                )
        else:
            k = 1.0 if self.run else 0.68
            delay = 0 if self.run else 2.6

            def sway(lag):
                return k * (arc(9, 15, 21, delay + lag) - 0.62 * arc(16, 21, 25, delay + lag))

            shift("neck_01", 2.9 * sway(0.2), -1.8 * sway(0))
            shift("head", 2.8 * sway(1.15), -0.9 * sway(0.75), -3.1 * sway(0.5))
            shift("jaw", 3.9 * sway(1.4))
            shift("clavicle_r", 0, 0.7 * sway(0.15), 1.5 * sway(0.4))
            shift("lowerarm_r", -3.9 * sway(0.65), 2.4 * sway(0.3))
            shift("hand_r", -8.0 * sway(1.35), 2.7 * sway(0.85), 3.0 * sway(1.65))
            shift("hand_l", 4.8 * sway(0.65), 2.0 * sway(0.25))
            for i in range(1, 4):
                shift("claw_%d_r" % i, -1.4 * sway(1.5 + i * 0.24))
                shift("talon_%d_r" % i, -1.9 * sway(1.85 + i * 0.24))

    def foot(self, side, R, h):
        t = self.t
        k, j = idx("foot_" + side), idx("ball_" + side)
        draw = tread(side, self.go, self.offset)[..., 2].min(1)
        draw = np.maximum(0.0, draw)
        H = lambda a, m, b: hump(t, a, m, b)
        if not self.stop:
            if side == "l":
                lift, land = (5, 15) if self.run else (6, 18)
                phase = ramp(t, lift, land)
                ang = ramp(t, lift - 1, land - 2)
                # Give the boot an independent arc even when the gait sample
                # is still at its first heel-strike pose.
                height = (8.2 if self.run else 5.8) * H(lift, land - 4, land)
                height = mix(height, draw, ramp(t, land - 1, land + 1))
                pitch = (10 if self.run else 6) * H(lift - 1, lift + 3, land - 2)
                if self.run:
                    height += 0.55 * H(5, 6, 9)
            else:
                lift = 13 if self.run else 22
                phase = ramp(t, lift - 6, lift + 4)
                ang = ramp(t, lift - 7, lift + 3)
                height = draw * ramp(t, lift - 1, lift + 2)
                if not self.run:
                    height += 0.54 * H(22, 23, 26)
                pitch = 0 * t
        elif side == "l":
            if self.run:
                phase = 1 - ramp(t, 5, 13)
                ang = 1 - ramp(t, 5, 13)
                height = PchipInterpolator(
                    [1, 2, 3, 4, 5.5, 8.5, 11, 12, 13, 30],
                    [*draw[:4], 13.8, 8.4, 3.6, 1.65, 0.04, 0],
                )(t)
                pitch = -8 * H(7, 11, 15)
            else:
                phase = 1 - ramp(t, 8, 18)
                ang = 1 - ramp(t, 8, 17)
                height = PchipInterpolator(
                    [1, 2, 3, 4, 5, 7, 10, 12, 15, 17, 18, 31],
                    [*draw[:4], 1.12, 2.45, 4.9, 5.45, 3.7, 1.05, 0.03, 0],
                )(t)
                pitch = -6 * H(11, 16, 20)
        else:
            lift, land = (13, 22) if self.run else (19, 26)
            phase = 1 - ramp(t, lift - 2, land)
            ang = 1 - ramp(t, lift - 4, land)
            height = mix(
                draw,
                (5.6 if self.run else 3.3) * H(lift, lift + 3, land),
                ramp(t, lift - 4, lift - 1),
            )
            pitch = (12 if self.run else 8) * H(lift - 4, lift, land - 1)
            height += 0.45 * H(lift, lift + 1, lift + 3) + 0.6 * H(land - 3, land - 1, land)
            if not self.run:
                height += 0.15 * H(1, 2, 4)
        # Blend foot orientation in global axes, preserving toe curl.
        qr = Rotation.from_matrix(self.ir[:, k]).as_quat()
        qg = Rotation.from_matrix(self.gr[:, k]).as_quat()
        R[:, k] = rotate(pitch, 0, 0) @ Rotation.from_quat(qmix(qr, qg, ang[:, None])).as_matrix()
        R[:, j] = (
            R[:, k]
            @ Rotation.from_quat(qmix(self.iq[:, j], self.gq[:, j], ang[:, None])).as_matrix()
        )
        h[:, j] = h[:, k] + mul(R[:, k], H_BIND[j] - H_BIND[k])
        locked = self.ip[:, k] + (self.offset[-1] if self.stop else 0.0)
        target = mix(locked, self.gp[:, k] + self.offset, phase[:, None])
        cloud = tread(side, skin(R, h), self.offset)
        cloud += ((target - self.offset) - h[:, k])[:, None]
        target[:, 2] += height - cloud[..., 2].min(1)
        target[:, :2] += pin(cloud, height)
        if side == "l":
            if self.stop:
                # The trailing boot sweeps forward as the torso decelerates.
                # Use world-space endpoints to avoid a knee jerk caused by
                # damping that swing twice via the changing playback rate.
                a, b = (4, 13) if self.run else (4, 18)
                v = target[a - 1, :2] - target[a - 2, :2]
                if self.run:
                    v[1] -= 1.85
                else:
                    v[1] -= 0.35
                target[a : b - 1, :2] = CubicHermiteSpline(
                    [a, b], target[[a - 1, b - 1], :2], [v, [0.0, 0.0]]
                )(t[a : b - 1])
            elif not self.run:
                a, b = 7, 18
                shape = ramp(t[a : b - 1], a, b)
                target[a : b - 1, :2] = mix(target[a - 1, :2], target[b - 1, :2], shape[:, None])
        for a, b in contact_ranges(height < 0.45):
            if a > 0:
                self.steps.append([a + 1, side])
        return leg(side, R, h, target - self.offset)

    def build(self):
        R, h = self.body()
        self.excess = {s: self.foot(s, R, h) for s in "rl"}
        # Half-sample FK can dip below the plane as the knee extends. Distribute
        # its deficit into the neighbouring support keys only, then re-solve.
        for _ in range(3):
            mid, off = doubled(skin(R, h), self.offset)
            for side in "rl":
                k = idx("foot_" + side)
                gap = tread(side, mid[1::2], off[1::2])[..., 2].min(1)
                lift = np.maximum(0.0, 0.002 - gap)
                lift = lift * (lift > 0.004)
                lift[[0, -1]] *= 2
                adjust = np.maximum(np.r_[0.0, lift], np.r_[lift, 0.0])
                adjust[[0, -1]] = 0
                if adjust.any():
                    target = h[:, k].copy()
                    target[:, 2] += adjust
                    leg(side, R, h, target)
        result = skin(R, h)
        result[0] = BANK[self.src][self.a - 1]
        result[-1] = BANK[self.dst][self.b - 1]
        return result


def doubled(frames, offset):
    hip, q = local(frames)
    hs = 0.5 * (hip[1:] + hip[:-1])
    qs = qmix(q[:-1], q[1:], 0.5)
    M = np.zeros((len(q) * 2 - 1, *frames.shape[1:]))
    M[::2] = frames
    M[1::2] = skin(*pose(hs, qs))
    d = np.zeros((len(M), 3))
    d[::2] = offset
    d[1::2] = 0.5 * (offset[1:] + offset[:-1])
    return M, d


def qa(frames, offset):
    values = {}
    M, d = doubled(frames, offset)
    for side in "rl":
        cloud = tread(side, M, d)
        z = cloud[..., 2]
        common = np.maximum(z[1:], z[:-1]) < 0.45
        move = norm(np.diff(cloud[..., :2], axis=0))
        shifts = np.array([np.median(s[m]) if m.any() else 0 for s, m in zip(move, common)])
        values[side] = dict(
            min_height_cm=float(z.min()),
            min_frame=float(1 + z.min(1).argmin() * 0.5),
            peak_contact_step_cm=float(shifts.max()),
            peak_frame=float(1.5 + shifts.argmax() * 0.5),
        )
    return values


def save(key):
    study = Study(key)
    frames = study.build().astype("f")
    d = study.offset.astype("f")
    check = qa(frames, d)
    assert all(max(x) < 0 for x in study.excess.values()), "Unreachable foot target"
    assert np.array_equal(frames[0], BANK[study.src][study.a - 1])
    assert np.array_equal(frames[-1], BANK[study.dst][study.b - 1])
    assert np.allclose(frames[:, 0], np.eye(3, 4), atol=1e-6)
    assert np.allclose(-np.diff(d[:, 1])[[0, -1]] * FPS, study.speed[[0, -1]], atol=0.0002)
    assert min(x["min_height_cm"] for x in check.values()) > -0.01
    assert max(x["peak_contact_step_cm"] for x in check.values()) < 0.2
    print(key, sorted(study.steps), check)
    meta = dict(
        key=key,
        source=study.src,
        target=study.dst,
        source_frame=study.a,
        target_frame=study.b,
        fps=FPS,
        frames=len(d),
        frame_origin=1,
        steps=sorted(study.steps),
        distance_cm=round(float(-study.offset[-1, 1]), 6),
        speed_cm_s=study.speed.round(6).tolist(),
        qa=check,
    )
    np.savez(OUT / (key + ".npz"), skin=frames, offset=d)
    (OUT / (key + ".json")).write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    for key in PLANS:
        save(key)
