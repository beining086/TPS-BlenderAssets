"""Draw Saltbound's three melee paths using the actual baked pose matrices.

Run 'python src/attack_chart.py' after src/poses.py. For an isolated bake,
use 'python src/attack_chart.py --poses work/attack/poses.npz'. A matching
poses.json beside the archive supplies one-based inclusive hit windows.

Requires NumPy, Pillow and NotoSansCJK-{Regular,Bold}.ttc (SC face at index 2).
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from rig import joints

ROOT = Path(__file__).resolve().parents[1]
PROBES = {"Swipe": "talon_2_r", "Slam": "talon_2_r", "Bite": "jaw"}
DEFAULT_FONTS = Path("/usr/share/fonts/opentype/noto")
SIZE = (2184, 1604)
BG, CARD, FG = "#13191C", "#1C2428", "#F5F1E9"
MUTED, TEXT, TRACE = "#ADBDC1", "#D0DADC", "#899DA4"
ACTIVE, GRID, AXIS, ROOT_MARK = "#FF9354", "#354146", "#627477", "#73CDC5"


def sample(archive, metadata):
    """Map each bone's bind-space tip into actor right/forward/up in cm."""
    skeleton = joints()
    names = list(skeleton)
    clips = json.loads(metadata.read_text(encoding="utf-8"))
    result = {}
    with np.load(archive, allow_pickle=False) as poses:
        for clip, bone in PROBES.items():
            row = clips[clip]
            frames = poses[clip]
            if frames.shape != (row["frames"], len(names), 3, 4):
                raise ValueError(f"{clip} is incompatible with the rig or frame count")
            if len(row["hits"]) != 1:
                raise ValueError(f"{clip} requires exactly one hit window")
            first, last = row["hits"][0]
            if not 1 <= first < last <= len(frames):
                raise ValueError(f"Invalid {clip} hit window {first}–{last}")

            # poses.py stores world pose @ inverse bind. Blender's -Y is
            # forward and the creature's right arm is on its negative X side.
            transform = frames[:, names.index(bone)]
            tip = np.asarray(skeleton[bone][1], dtype=np.float64)
            xyz = (transform[:, :, :3] @ tip + transform[:, :, 3]) * (-1, -1, 1)
            if not np.isfinite(xyz).all():
                raise ValueError(f"Non-finite trajectory for {clip}")
            result[clip] = dict(label=row["label"], probe=bone,
                                hits=row["hits"], data=xyz.tolist())
    return result


class Chart:
    """Twice-resolution canvas with a shared centimetre scale across all views."""

    scale = 2

    def __init__(self, fonts):
        self.fonts = fonts
        self.cache = {}
        self.image = Image.new("RGB", self.xy(SIZE), BG)
        self.draw = ImageDraw.Draw(self.image)

    def xy(self, point):
        return tuple(round(n * self.scale) for n in point)

    def text(self, x, y, value, size, color=FG, bold=False, anchor="lm"):
        key = size, bold
        if key not in self.cache:
            face = "Bold" if bold else "Regular"
            filename = self.fonts / f"NotoSansCJK-{face}.ttc"
            self.cache[key] = ImageFont.truetype(str(filename), size * self.scale, index=2)
        self.draw.text(self.xy((x, y)), str(value), font=self.cache[key],
                       anchor=anchor, fill=color)

    def line(self, pts, color, width):
        self.draw.line([self.xy(p) for p in pts], fill=color,
                       width=round(width * self.scale), joint="curve")

    def dot(self, x, y, r, color):
        self.draw.ellipse(self.xy((x-r, y-r, x+r, y+r)), fill=color)

    def rect(self, x0, y0, x1, y1, color):
        self.draw.rectangle(self.xy((x0, y0, x1, y1)), fill=color)

    def triangle(self, points):
        self.draw.polygon([self.xy(p) for p in points], fill=ROOT_MARK)

    def header(self):
        self.rect(65, 39, 75, 116, ACTIVE)
        self.text(104, 74, "盐壳   /   近战轨迹", 56, FG, True)
        self.text(679, 83, "SALTBOUND     V2", 27, MUTED, True)
        self.line([(1073, 77), (1115, 77)], TRACE, 5)
        self.line([(1241, 77), (1283, 77)], ACTIVE, 5)
        self.dot(1537, 77, 9, FG)
        self.dot(1537, 77, 5, CARD)
        self.dot(1717, 77, 8, ACTIVE)
        self.triangle([(1890, 67), (1900, 86), (1880, 86)])
        for x, label in [(1094, "全程"), (1262, "建议判定区间"), (1537, "起帧"),
                         (1717, "止帧"), (1890, "根骨与朝向")]:
            self.text(x + 34, 77, label, 25, TEXT)
        self.text(66, 168, "俯视图中敌人朝上，自身右侧为正。侧视图中敌人朝右。每个网格代表 50 厘米。", 27, TEXT)
        self.text(2118, 168, "单位  cm     /     30 fps     /     帧号从 1 开始",
                  26, MUTED, anchor="rm")

    def plot(self, x, path, window, overhead):
        # Identical scale in all six panels allows range comparisons.
        cm = 1.41
        if overhead:
            xs, ys = (-150, 150), (-50, 200)
            top, title, axes = 441, "俯视", (0, 1)
            tx = x + 334
        else:
            xs, ys = (-50, 200), (0, 300)
            top, title, axes = 947, "侧视", (1, 2)
            tx = x + 334 - 75 * cm
        ty = top + ys[1] * cm

        def screen(u, v):
            return tx + cm * u, ty - cm * v

        def project(p):
            return screen(p[axes[0]], p[axes[1]])

        for j in range(xs[0], xs[1] + 1, 50):
            self.line([screen(j, ys[0]), screen(j, ys[1])],
                      GRID if j else AXIS, 1.5 if j else 2)
            u, v = screen(j, ys[0])
            self.text(u, v + 25, str(j).replace("-", "−"), 20, MUTED, anchor="mm")
        for j in range(ys[0], ys[1] + 1, 50):
            self.line([screen(xs[0], j), screen(xs[1], j)],
                      GRID if j else AXIS, 1.5 if j else 2)
            u, v = screen(xs[0], j)
            self.text(u - 14, v, str(j).replace("-", "−"), 20, MUTED, anchor="rm")

        self.line(map(project, path), TRACE, 4)
        self.line(map(project, window), ACTIVE, 6.5)
        for p in window[1:-1]:
            self.dot(*project(p), 6.9, CARD)
            self.dot(*project(p), 4.4, ACTIVE)
        self.dot(*project(window[-1]), 11.3, CARD)
        self.dot(*project(window[-1]), 8.7, ACTIVE)
        self.dot(*project(window[0]), 11.3, CARD)
        self.dot(*project(window[0]), 8.9, FG)
        self.dot(*project(window[0]), 4.5, CARD)
        if overhead:
            self.triangle([(tx, ty-11), (tx+9, ty+7), (tx-9, ty+7)])
        else:
            self.triangle([(tx+11, ty), (tx-7, ty-9), (tx-7, ty+9)])
        self.text(x + 28, top - 32, title, 23, MUTED, True)

    def column(self, index, name, info):
        x = 65 + index * 693
        first, last = info["hits"][0]
        path = np.asarray(info["data"])
        window = path[first-1:last]
        peak = int(window[:, 1].argmax())
        reach = round(window[peak, 1])
        low = round(max(0, window[:, 2].min()))
        high = round(window[:, 2].max())
        self.rect(x, 226, x + 668, 1479, CARD)
        self.text(x + 28, 271, f"{index+1:02d}", 24, ACTIVE, True)
        self.text(x + 83, 269, info["label"], 35, FG, True)
        self.text(x + 264, 274, name, 25, MUTED)
        self.text(x + 640, 271, f"F{first:02d} – {last:02d}", 30, ACTIVE, True, "rm")
        self.line([(x + 28, 315), (x + 640, 315)], GRID, 2)
        probe = info["probe"]
        self.text(x + 28, 360, "下颌" if probe == "jaw" else "中爪尖", 26, TEXT, True)
        self.text(x + 640, 360, probe, 25, MUTED, anchor="rm")
        self.plot(x, path, window, overhead=True)
        self.plot(x, path, window, overhead=False)
        self.line([(x + 28, 866), (x + 640, 866)], GRID, 2)
        self.text(x + 28, 1442, "最大前伸", 23, MUTED)
        self.text(x + 151, 1440, f"{reach} cm", 29, FG, True)
        self.text(x + 284, 1442, f"F{first+peak}", 22, ACTIVE, True)
        self.text(x + 391, 1442, "高度", 23, MUTED)
        self.text(x + 640, 1442, f"{low} – {high} cm", 25, FG, True, "rm")

    def render(self, data):
        self.header()
        for i, (name, info) in enumerate(data.items()):
            self.column(i, name, info)
        self.text(65, 1535, "前伸距离和高度取自橙色区间内的骨骼末端，未计入角色移动、其他爪尖与碰撞半径。", 26, TEXT)
        self.text(2118, 1535, "SALTBOUND      /      ATTACK PATHS", 23, MUTED, True, "rm")
        return self.image.resize(SIZE, Image.Resampling.LANCZOS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poses", type=Path, default=ROOT / "work/poses.npz")
    parser.add_argument("--meta", type=Path, help="Defaults to poses.json next to the archive")
    parser.add_argument("--out", type=Path, default=ROOT / "UE5/Docs/AttackPaths.png")
    parser.add_argument("--font-dir", type=Path, default=DEFAULT_FONTS)
    parser.add_argument("--samples", type=Path, help="Optional sample JSON for FBX checks")
    args = parser.parse_args()
    data = sample(args.poses, args.meta or args.poses.with_suffix(".json"))
    image = Chart(args.font_dir).render(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    image.save(args.out)
    if args.samples:
        args.samples.parent.mkdir(parents=True, exist_ok=True)
        args.samples.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {args.out} ({image.width} x {image.height})")


if __name__ == "__main__":
    main()
