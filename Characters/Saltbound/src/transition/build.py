"""Measure selected in-place Saltbound transitions from v2/work/poses.npz (30 fps).

Run python src/transition/build.py from v2/. Distances are centimetres.
An interval of B samples here has B+1 endpoints, including alpha 0 and 1.
The animation graph is approximated with shortest-arc normalized quaternion
blending in local joint bases; no contact solver or root motion is assumed.
"""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from scipy.spatial.transform import Rotation as R
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import rig

META = json.loads((ROOT / "work/poses.json").read_text(encoding="utf-8"))
DATA = np.load(ROOT / "work/poses.npz")
MESH = np.load(ROOT / "work/sculpt.npz")
J = rig.joints()
K = list(J)
H = np.array([J[k][0] for k in K], float)
T = np.array([J[k][1] for k in K], float)
prev = np.array([K.index(J[k][2]) if J[k][2] else 0 for k in K])
assert K == MESH["names"].tolist(), "Expected the original Saltbound joint order"
keys = [
    "pelvis",
    "calf_r",
    "calf_l",
    "foot_r",
    "foot_l",
    "hand_r",
    "hand_l",
    "talon_2_r",
    "head",
    "upperarm_r",
    "upperarm_l",
]
pairs = ["Walk", "Limp", "Run"]
hits = ["Swipe", "Slam", "Bite"]
turns = ["TurnL", "TurnR"]
idx = np.array([K.index(k) for k in keys])


def xyz(k):
    return K.index(k)


def norm(v):
    return np.linalg.norm(v, axis=-1)


def mul(R, v):
    return (R @ v[..., None])[..., 0]


def ramp(x):
    x = np.clip(x, 0, 1)
    return 3 * x * x - 2 * x * x * x


def nlerp(src, target, w):
    q = src * (1 - w) + target * np.where((src * target).sum(-1, keepdims=True) < 0, -w, w)
    return q / norm(q)[..., None]


def qrot(q):
    return R.from_quat(q.reshape(-1, 4)).as_matrix().reshape(q.shape[:-1] + (3, 3))


class Sole:
    def __init__(self, side):
        p = MESH["P"]
        g = MESH["G"][:, [list(MESH["names"]).index(k) for k in K]]
        self.ids = [xyz(k + "_" + side) for k in ["foot", "ball"]]
        ids = np.isin(g.argmax(1), self.ids) & (p[:, 2] < 8.0)
        assert abs(g[ids][:, self.ids].sum(1) - 1).max() < 1e-5
        self.A = (
            (g[ids][:, self.ids, None] * np.c_[p[ids], np.ones(ids.sum())][:, None, :])
            .reshape(ids.sum(), 8)
            .astype("f")
        )

    def skin(self, m):
        sub = m[..., self.ids, :, :]
        n = sub.shape[:-3]
        return (
            (sub.swapaxes(-3, -2).reshape(-1, 8).astype("f") @ self.A.T)
            .reshape(*n, 3, -1)
            .swapaxes(-2, -1)
        )


boots = [Sole(side) for side in "rl"]


class Film:
    def __init__(self, name):
        self.n = name
        self.m = DATA[name].astype(float)
        self.desc = META[name]
        self.N = len(self.m)
        self.speed = self.desc["speed_cm_s"]
        self.cyclic = name in pairs + ["Idle"]
        self.yaw = self.desc["yaw_deg"]
        self.ori = self.m[:, :, :, :3]
        self.H = mul(self.ori, H) + self.m[:, :, :, 3]
        self.local = self.ori[:, prev].transpose(0, 1, 3, 2) @ self.ori
        self.q = R.from_matrix(self.local.reshape(-1, 3, 3)).as_quat().reshape(self.N, -1, 4)
        self.features = self.H[:, idx].copy()
        self.features[:, 7] = (
            mul(self.ori[:, xyz("talon_2_r")], T[xyz("talon_2_r")])
            + self.m[:, xyz("talon_2_r"), :, 3]
        )
        self.low = np.stack([boot.skin(self.m)[:, :, 2].min(1) for boot in boots], -1)

    def map(self, index):
        return index % (self.N - 1) if self.cyclic else index.clip(0, self.N - 1)


def loadfilms():
    return {n: Film(n) for n in pairs + turns + hits + ["Idle"]}


def alpha_time(a, b, B):
    """Pad the interval by one sample at each end to evaluate acceleration."""
    t = np.arange(-1, B + 2)
    w = ramp(t / B)
    velocity = a.speed + (b.speed - a.speed) * w
    along = np.r_[0.0, np.cumsum(0.5 * (velocity[1:] + velocity[:-1]) / 30.0)]
    along -= along[1]
    return t, w, velocity, along


def windows(a, b, start, target, B, native):
    t, w, velocity, along = alpha_time(a, b, B)

    def positions(clip, first):
        if clip.speed and not native:
            delta = along * 30 / clip.speed
        else:
            delta = t
        return first[:, None] + delta

    return positions(a, start), positions(b, target), t, w


def frac(clip, index, value, quat=False):
    lo = np.floor(index + 1e-6).astype(int)
    f = index - lo
    q = value[clip.map(lo)]
    p = value[clip.map(lo + 1)]
    for _ in range(q.ndim - 2):
        f = f[..., None]
    return nlerp(q, p, f) if quat else (1.0 - f) * q + f * p


def frame(clip, index):
    return float(round(float(clip.map(index) + 1), 3))


def assess(clip, index):
    low = frac(clip, index, clip.low)
    return frac(clip, index, clip.features), low, low < 0.45


def reconstruct(a, b, i, j, w):
    """Blend joint rotations in local space and recover global joint tracks."""
    q = nlerp(frac(a, i, a.q, True), frac(b, j, b.q, True), w[None, :, None, None])
    L = qrot(q)
    R0 = np.empty_like(L)
    H0 = np.empty_like(L[..., 0])
    R0[:, :, 0] = L[:, :, 0]
    H0[:, :, 0] = 0.0
    H0[:, :, 1] = (
        frac(a, i, a.H[:, 1]) * (1 - w[None, :, None]) + frac(b, j, b.H[:, 1]) * w[None, :, None]
    )
    for l in range(1, len(K)):
        p = prev[l]
        R0[:, :, l] = R0[:, :, p] @ L[:, :, l]
        if l > 1:
            H0[:, :, l] = H0[:, :, p] + mul(R0[:, :, p], H[l] - H[p])
    return R0, H0


def metrics(a, b, start, target, B, native):
    """Compare support, world-space drift and joint spacing through one transition."""
    i, j, t, w = windows(a, b, start, target, B, native)
    R0, H0 = reconstruct(a, b, i, j, w)
    _, _, _, along = alpha_time(a, b, B)
    yaw = np.zeros(i.shape) if not a.yaw else np.deg2rad(-a.yaw * (i - (a.N - 1)) / (a.N - 1))
    A = R.from_euler("z", yaw.reshape(-1, 1)).as_matrix().reshape(*yaw.shape, 1, 3, 3)
    R1 = A @ R0
    H1 = mul(A, H0)
    H1[..., 1] -= along[None, :, None]
    m = np.concatenate([R1, (H1 - mul(R1, H))[..., None]], -1)
    # Inspect every lower-boot vertex. Only compare the same point across
    # adjacent frames. A rolling heel may transfer support to the toe box.
    height = []
    observed = []
    for boot in boots:
        x = boot.skin(m[:, 1:-1])
        z = x[..., 2]
        bottom = z.min(2)
        height.append(bottom)
        movement = np.diff(x[..., :2], axis=1)
        valid = (z[:, :-1] < 0.45) & (z[:, 1:] < 0.45)

        def travel(mask):
            count = mask.sum(-1)
            return (movement * mask[..., None]).sum(-2) / np.maximum(1, count)[..., None]

        observed.append(travel(valid))
    height = np.stack(height, -1)
    obs = np.stack(observed, 2)
    support = height < 0.45
    low = height.min((1, 2))
    high = height.min(2).max(1)
    # Weighted pose discrepancy at the middle of the crossfade. The two
    # actors are co-located and have the same heading for these comparisons.
    pa, _, ca = assess(a, i)
    pb, _, cb = assess(b, j)
    d = norm(pa - pb)
    mass = 4 * w * (1 - w)
    mass /= mass.sum()
    gap = (d * mass[None, :, None]).sum(1)
    points = H1[:, :, idx].copy()
    points[:, :, 7] += mul(R1[:, :, xyz("talon_2_r")], T[xyz("talon_2_r")] - H[xyz("talon_2_r")])
    acc = norm(np.diff(points, n=2, axis=1))
    arm = acc[:, :, 5:7].max((1, 2))
    thigh = acc[:, :, :3].max((1, 2))
    common = ca & cb
    assert len(start) == 1

    def frames(x):
        ix = np.flatnonzero(x)
        if not len(ix):
            return []
        return [[int(a[0]), int(a[-1])] for a in np.split(ix, np.flatnonzero(np.diff(ix) > 1) + 1)]

    def num(x):
        return float(round(float(x), 2))

    def phase(x):
        return "".join(s for s, p in zip("RL", x) if p) or "-"

    return dict(
        source=a.n,
        target=b.n,
        source_start=round(float(start[0] + 1), 5),
        target_start=round(float(target[0] + 1), 5),
        source_end=frame(a, i[0, -2]),
        target_end=frame(b, j[0, -2]),
        intervals=B,
        seconds=round(B / 30.0, 4),
        speed=[a.speed, b.speed],
        distance_cm=num(along[-2]),
        support_from=phase(ca[0, 1]),
        support_to=phase(cb[0, 1]),
        end_support=phase(cb[0, -2]),
        common_mid=phase(common[0, 1 + B // 2]),
        support_frames={s: frames(support[0, :, u]) for u, s in enumerate("RL")},
        gap_cm=dict(
            pelvis=num(gap[0, 0]),
            knees=[num(x) for x in gap[0, 1:3]],
            boots=[num(x) for x in gap[0, 3:5]],
            wrists=[num(x) for x in gap[0, 5:7]],
            claw=num(gap[0, 7]),
        ),
        contact_drift_cm=[num(x) for x in norm(obs[0]).sum(0)],
        support_gap_cm=num(high[0]),
        minimum_z_cm=num(low[0]),
        peak_delta_cm_per_frame2=dict(wrist=num(arm[0]), leg=num(thigh[0])),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "UE5/Docs/TransitionSamples.json")
    options = parser.parse_args()
    c = loadfilms()
    summary = {}

    def add(alias, a, b, i, j, B, mode="distance"):
        a, b = c[a], c[b]
        i, j = np.asarray([i - 1]), np.asarray([j - 1])
        native = mode == "native"
        r = metrics(a, b, i, j, B, native)
        if native:
            for k in ("source_start", "source_end", "target_start", "target_end"):
                r[k] = int(r[k])
        st, en, t, w = windows(a, b, i, j, B, native)
        t, w, velocity, along = alpha_time(a, b, B)
        r["clock"] = mode
        r["samples"] = [
            dict(
                k=int(t[u]),
                frame_A=frame(a, st[0, u]),
                frame_B=frame(b, en[0, u]),
                alpha=round(float(w[u]), 6),
                speed=round(float(velocity[u]), 4),
                distance=round(float(along[u]), 4),
                ue_yaw_deg=round(float(a.yaw * (st[0, u]) / (a.N - 1)), 4),
            )
            for u in range(1, B + 2)
        ]
        summary[alias] = r

    # Candidate entries fixed by phase and pose review. Run the exact same
    # pairs on a revised animation bank to remeasure all contact windows.
    add("walk_limp", "Walk", "Limp", 33, 91, 6)
    add("limp_walk", "Limp", "Walk", 11, 54, 5)
    add("walk_run", "Walk", "Run", 63, 32, 6)
    add("walk_run_early", "Walk", "Run", 23, 12, 5)
    add("run_walk", "Run", "Walk", 11, 19, 6)
    add("run_brake", "Run", "Walk", 22, 42, 5)
    add("turnL_walk", "TurnL", "Walk", 31, 28, 10)
    add("turnR_walk", "TurnR", "Walk", 29, 8, 8)
    for n, idle in zip(hits, [160, 157, 1]):
        add("idle_" + n, "Idle", n, idle, 1, 4)
        add("walk_" + n, "Walk", n, 52, 1, 6)
        add("soft_walk_" + n, "Walk", n, 52, 1, 8)
        add("brake_" + n, "Walk", n, 42 + 5 * (284 + 92) / (2 * 92), 1, 6)
        add(n + "_walk", n, "Walk", c[n].N - 8, 13, 8)

    # Control cases use direct stops, mismatched strides or late turn exits.
    add("test_run_stop_native", "Run", "Swipe", 11, 1, 6, "native")
    add("test_run_stop_distance", "Run", "Swipe", 11, 1, 6)
    add("test_limp_run", "Limp", "Run", 7, 25, 6)
    add("test_run_limp", "Run", "Limp", 23, 103, 6)
    add("test_walk_limp_native", "Walk", "Limp", 33, 91, 6, "native")
    add("test_held_turnR", "TurnR", "Walk", 37, 8, 8)
    add("test_held_turnL", "TurnL", "Walk", 41, 28, 10)
    out = dict(
        fps=30,
        frame_origin=1,
        foot_order=["r", "l"],
        units="cm, degrees, s",
        root_motion=False,
        source="work/poses.npz and work/poses.json",
        sole_threshold_cm=0.45,
        simulated=True,
        foot_lock=False,
        notes="Actor speed follows alpha. Gait sample times use integrated distance / reference speed. Stationary clips stay at 1x. Keys prefixed test_ are diagnostics only. Support frames are zero-based blend offsets, not clip frame numbers.",
        transitions=summary,
    )
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Wrote", len(summary), "measurements to", options.out)


if __name__ == "__main__":
    main()
