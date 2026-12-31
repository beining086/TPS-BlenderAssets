"""Saltbound V2. Select the existing Saltbound Skeleton, then run in UE5 Editor.

Creates independent animation sequences only. See Docs/Upgrade_zh.md.
The optional checksum manifest uses forward slashes relative to this file.
"""
import hashlib
import json
from pathlib import Path
import re

import unreal as ue


DEST = "/Game/SaltboundV2_Upgrade/Animations"
SOURCE = Path(__file__).resolve().parent
VERIFY_CHECKSUMS = True
CVAR = "Interchange.FeatureFlags.Import.FBX"
PREFIX = "Saltbound V2 | "
FRAMES = {
    "Idle": 165, "Search": 129, "Haul": 119, "Alert": 83,
    "Walk": 83, "Limp": 109, "Run": 42, "Backpedal": 79,
    "StrafeL": 73, "StrafeR": 74, "TurnL": 41, "TurnR": 37,
    "Swipe": 74, "Slam": 95, "Bite": 78, "DeathFront": 78,
}
BONES = set("""
root pelvis spine_01 spine_02 spine_03 neck_01 head jaw
thigh_l calf_l foot_l ball_l clavicle_l upperarm_l lowerarm_l hand_l
thigh_r calf_r foot_r ball_r clavicle_r upperarm_r lowerarm_r hand_r
claw_1_r talon_1_r claw_2_r talon_2_r claw_3_r talon_3_r
thumb_01_l thumb_02_l index_01_l index_02_l middle_01_l middle_02_l
ring_01_l ring_02_l pinky_01_l pinky_02_l
""".split())


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("无法读取 {}，请检查解压目录。".format(path)) from exc
    require(isinstance(data, dict), "{} 的格式应为 JSON 对象。".format(path))
    return data


def source_clips():
    folder = SOURCE / "Animations"
    require(folder.is_dir(), "缺少 Animations 目录。请先完整解压到本地。")
    expected = {"AS_Saltbound_" + key: count for key, count in FRAMES.items()}
    files = {p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".fbx"}
    names = {key + ".fbx" for key in expected}
    require(files == names, "应有 16 个指定 FBX。缺少 {}，多出 {}。".format(
        sorted(names - files), sorted(files - names)))
    metadata = SOURCE / "Docs" / "Animations.json"
    if metadata.is_file():
        info = read_json(metadata)
        require(set(info) == set(expected), "Docs/Animations.json 与 V2 的 16 个动作名称不符。")
        for name, row in info.items():
            require(isinstance(row, dict) and type(row.get("frames")) is int and row["frames"] > 1,
                    "动作帧数无效，检查 Docs/Animations.json 中的 " + name)
            expected[name] = row["frames"]
    manifest = SOURCE / "Docs" / "SHA256.json"
    hashes = read_json(manifest) if VERIFY_CHECKSUMS and manifest.is_file() else None
    if hashes is None:
        ue.log_warning(PREFIX + "未核验 SHA-256，请确保文件来自同一份 V2 包。")
    result = []
    for name, count in expected.items():
        path = folder / (name + ".fbx")
        binary = path.read_bytes()
        require(binary.startswith(b"Kaydara FBX Binary  "), path.name + " 不是二进制 FBX。")
        if hashes is not None:
            key = "Animations/" + path.name
            require(hashlib.sha256(binary).hexdigest() == str(hashes.get(key, "")).lower(),
                    key + " 缺少校验值或内容已更改。请重新解压，或按手工流程导入自制动作。")
        result.append((path, (count - 1) / 30.0))
    return result


def selected_skeleton():
    chosen = list(ue.EditorUtilityLibrary.get_selected_assets())
    require(len(chosen) == 1 and isinstance(chosen[0], ue.Skeleton),
            "请在内容浏览器中只选中一个 Saltbound 的 Skeleton 骨架资产。请勿选择网格或动画。")
    skeleton = chosen[0]
    try:
        if hasattr(skeleton, "get_reference_pose"):
            pose = skeleton.get_reference_pose()
        else:
            pose = ue.AnimPoseExtensions.get_reference_pose(skeleton)
        names = (pose.get_bone_names() if hasattr(pose, "get_bone_names")
                 else ue.AnimPoseExtensions.get_bone_names(pose))
    except Exception as exc:
        raise RuntimeError("当前编辑器无法读取参考骨架。请检查插件，或按 Upgrade_zh.md 手工导入。") from exc
    actual = {str(n).lower() for n in names}
    require(actual == BONES, "骨架与 Saltbound 的 40 个骨名不符。缺少 {}，额外 {}。".format(
        sorted(BONES - actual), sorted(actual - BONES)))
    return skeleton


def check_destination(lib, clips):
    require(re.fullmatch(r"/Game/[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*", DEST),
            "DEST 必须是 /Game/ 下的新目录，只用英文、数字、下划线和正斜杠。")
    require(DEST.split("/")[2].lower() != "saltbound",
            "请在首版 /Game/Saltbound 目录之外建立新的目标目录。")
    parts = DEST.split("/")
    for n in range(3, len(parts) + 1):
        segment = "/".join(parts[:n])
        require(not lib.does_asset_exist(segment), "路径与已有资产同名 " + segment)
    if lib.does_directory_exist(DEST):
        require(not lib.list_assets(DEST, recursive=True, include_folder=True),
                DEST + " 已有内容。请将 DEST 改为新目录后再执行。")
    for path, _ in clips:
        require(not lib.does_asset_exist(DEST + "/" + path.stem), "已有同名资产 " + path.stem)


def props(obj, **values):
    for key, value in values.items():
        obj.set_editor_property(key, value)
    return obj


def make_task(path, skeleton):
    kind = ue.FBXImportType.FBXIT_ANIMATION
    ui = props(ue.FbxImportUI(), automated_import_should_detect_type=False,
               import_as_skeletal=True, import_mesh=False, import_animations=True,
               import_materials=False, import_textures=False, create_physics_asset=False,
               original_import_type=kind, mesh_type_to_import=kind, skeleton=skeleton,
               override_full_name=True, override_animation_name=path.stem)
    props(ui.get_editor_property("skeletal_mesh_import_data"),
          use_t0_as_ref_pose=False, update_skeleton_reference_pose=False)
    props(ui.get_editor_property("anim_sequence_import_data"),
          import_bone_tracks=True, import_custom_attribute=False, use_default_sample_rate=True,
          animation_length=ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
          convert_scene=True, convert_scene_unit=True, force_front_x_axis=False,
          import_translation=ue.Vector(0, 0, 0), import_rotation=ue.Rotator(0, 0, 0),
          import_uniform_scale=1.0)
    return props(ue.AssetImportTask(), filename=str(path), destination_path=DEST,
                 destination_name=path.stem, automated=True, replace_existing=False,
                 replace_existing_settings=False, save=False, factory=ue.FbxFactory(), options=ui)


def import_clips(clips, skeleton, lib, root_lock=None):
    tools = ue.AssetToolsHelpers.get_asset_tools()
    imported = []
    for path, seconds in clips:
        package = DEST + "/" + path.stem
        require(not lib.does_asset_exist(package), "已有同名资产 " + package)
        task = make_task(path, skeleton)
        tools.import_asset_tasks([task])
        objects = list(task.get_objects() or []) if hasattr(task, "get_objects") else []
        if not objects:
            objects = [lib.load_asset(p) for p in task.get_editor_property("imported_object_paths")]
        require(len(objects) == 1 and isinstance(objects[0], ue.AnimSequence),
                path.name + " 未生成单独的 AnimSequence，请检查 FBX 导入器和 Output Log。")
        clip = objects[0]
        require(clip.get_path_name() == package + "." + path.stem,
                "导入路径或名称意外变化 " + clip.get_path_name())
        require(clip.get_editor_property("skeleton") == skeleton, path.name + " 关联了错误的骨架。")
        length = clip.get_play_length()
        require(abs(length - seconds) < 0.001,
                "{} 应为 {:.4f} 秒，实际 {:.4f} 秒。请检查采样率与时间范围。".format(
                    path.stem, seconds, length))
        if root_lock is None:
            props(clip, enable_root_motion=False)
        else:
            props(clip, enable_root_motion=True, root_motion_root_lock=root_lock, force_root_lock=False)
            require(clip.get_editor_property("enable_root_motion")
                    and clip.get_editor_property("root_motion_root_lock") == root_lock
                    and not clip.get_editor_property("force_root_lock"),
                    "未能启用根运动，检查 " + path.name)
        imported.append(clip)
    # Save only the new sequences, never the skeleton, mesh or another package.
    for clip in imported:
        require(lib.save_loaded_asset(clip, only_if_is_dirty=False),
                "无法保存 " + clip.get_path_name() + "，请检查权限和源代码管理。")
    ue.log(PREFIX + "已保存 {} 个 AnimSequence 到 {}，骨架为 {}。".format(
        len(imported), DEST, skeleton.get_path_name()))


def run_import(clips, root_lock=None):
    skeleton = selected_skeleton()
    lib = ue.EditorAssetLibrary
    check_destination(lib, clips)
    require(hasattr(ue, "FbxFactory") and hasattr(ue, "FbxImportUI"),
            "当前版本缺少传统 FBX 工厂，请使用 Upgrade_zh.md 的手工流程。")
    version = re.match(r"(\d+)\.(\d+)", ue.SystemLibrary.get_engine_version())
    require(version and int(version.group(1)) == 5, "请在 Unreal Engine 5 编辑器内使用。")
    system = ue.SystemLibrary
    toggle = int(version.group(2)) >= 5 and system.get_console_variable_int_value(CVAR) == 1
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world() if toggle else None
    try:
        if toggle:
            system.execute_console_command(world, CVAR + " 0")
            require(system.get_console_variable_int_value(CVAR) == 0,
                    "无法切换至传统 FBX 导入器，请按手工流程导入。")
        import_clips(clips, skeleton, lib, root_lock)
    finally:
        if toggle:
            system.execute_console_command(world, CVAR + " 1")


def main():
    run_import(source_clips())


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        ue.log_error(PREFIX + str(error) + " 已停止。请检查目标目录和 Output Log，参阅 Docs/Upgrade_zh.md。")
        raise
