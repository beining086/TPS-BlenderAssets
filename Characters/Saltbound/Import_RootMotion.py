"""Optional batch import of the 8 movement variants and 4 start/stop clips.

Select the Saltbound Skeleton in UE's Content Browser first. Keep the UE5,
RootMotion and StartsStops folders beside this file. Does not modify the
source skeleton, optional continuous performance or any in-place animation.
"""
from pathlib import Path
import hashlib
import importlib.util
import unreal as ue

DEST = "/Game/SaltboundV2_RootMotion/Animations"
BASE = Path(__file__).resolve().parent
EXPECTED = {
    "RootMotion": {"Walk": 83, "Limp": 109, "Run": 42, "Backpedal": 79,
                   "StrafeL": 73, "StrafeR": 74, "TurnL": 41, "TurnR": 37},
    "StartsStops": {"IdleToWalk": 29, "WalkToIdle": 31, "IdleToRun": 25, "RunToIdle": 30},
}


def helper():
    path = BASE / "UE5" / "Import_Animations_Only.py"
    if not path.is_file():
        raise RuntimeError("请完整解压更新合包或完整包。缺少 UE5/Import_Animations_Only.py。")
    spec = importlib.util.spec_from_file_location("saltbound_local_import", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "run_import"):
        raise RuntimeError("导入工具版本不匹配。请从同一份压缩包重新解压所有导入脚本。")
    mod.DEST = DEST
    return mod


def source_clips(mod):
    result = []
    for group, expected in EXPECTED.items():
        root = BASE / group
        sums = mod.read_json(root / "Docs" / "SHA256.json")
        report = root / "Docs" / "Readback.json"
        mod.require(hashlib.sha256(report.read_bytes()).hexdigest() == sums.get("Docs/Readback.json"),
                    group + " 的回读记录与校验文件不匹配。")
        data = mod.read_json(report)
        keys = {"AS_Saltbound_RM_" + name for name in expected}
        mod.require(data.get("fps") == 30 and data.get("root_bone") == "root"
                    and data.get("bones") == 40 and data.get("all_frames_checked")
                    and set(data["clips"]) == keys, group + " 的骨架、帧率或片段清单不匹配。")
        mod.require({p.stem for p in (root / "Animations").glob("*.fbx")} == keys,
                    group + " 动画目录内容不完整，或存在额外的 FBX 文件。")
        for key, n in expected.items():
            stem = "AS_Saltbound_RM_" + key
            rel = "Animations/" + stem + ".fbx"
            path = root / rel
            raw = path.read_bytes()
            mod.require(data["clips"][stem]["frames"] == n
                        and raw.startswith(b"Kaydara FBX Binary  ")
                        and hashlib.sha256(raw).hexdigest() == sums.get(rel),
                        group + "/" + rel + " 与该版的帧数或内容不符。请重新解压。")
            result.append((path, (n - 1) / 30.0))
    return result


def main():
    mod = helper()
    clips = source_clips(mod)
    lock = getattr(getattr(ue, "RootMotionRootLock", None), "ANIM_FIRST_FRAME", None)
    mod.require(lock is not None,
                "当前编辑器无法读取 Anim First Frame。请使用 RootMotion/README_zh.md 中的手工步骤。")
    mod.run_import(clips, root_lock=lock)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        ue.log_error("Saltbound V2 | " + str(error) + " 请检查目标目录及 Output Log。")
        raise
