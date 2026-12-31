# -*- coding: utf-8 -*-
"""UE 5.5 Editor only. Run the packaged Tools/Import_Rasp.py from the editor.
No config writes, console commands, overwrite, reimport, delete, or Save All.
"""
from pathlib import Path
import unreal as ue

SOURCE = Path(__file__).resolve().parent.parent
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
LEGACY_HELP = ("若 FBX 由 Interchange 接管，在 Output Log 的 Cmd 输入 "
               + INTERCHANGE + " 0 临时切换到传统 FBX，再运行。详见 Automation_zh.md。")
TEXTURES = ("BaseColor", "Normal_DX", "ORM", "Tissue")
# Expected source keys including both endpoints. A clip lasts (keys - 1) / 30.
KEYS = {
    "Idle": dict(Idle=145, IdleAlert=75, Listen=70, CrawlIdle=101),
    "Locomotion": dict(Walk=45, Limp=57, Backpedal=41, StrafeLeft=31,
                       StrafeRight=31, Run=25, RushLow=23, TurnLeft90=36,
                       TurnRight90=36, WalkStart=19, WalkStop=22, Crawl=37),
    "Attack": dict(SwipeRight=53, RakeLow=48, DoubleRend=65, OverheadCrush=72,
                   LungeBite=57, Pounce=71, CrawlRake=44),
    "Reaction": dict(HitFront=26, HitBack=28, HitLeft=27, HitRight=27,
                     HitHead=31, HitLegLeft=41, HitLegRight=41, StaggerBack=50),
    "Death": dict(DeathBack=85, DeathFront=91, DeathCrawl=61),
    "Special": dict(Roar=82, GetUpBack=72, DropToCrawl=35, RiseFromCrawl=44, GetUpFront=69),
}
ROOT_MOTION = set(KEYS["Locomotion"]) | {"LungeBite", "Pounce", "StaggerBack"}
LOOPS = {"Idle", "IdleAlert", "CrawlIdle", "Crawl", "Walk", "Limp", "Backpedal",
         "StrafeLeft", "StrafeRight", "Run", "RushLow"}


class StopImport(RuntimeError):
    """Abort on cancellation, directory conflicts and out-of-scope paths."""


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def put(obj, **pairs):
    for key, value in pairs.items():
        obj.set_editor_property(key, value)


def check_props(obj, **pairs):
    for key, expected in pairs.items():
        actual = obj.get_editor_property(key)
        check(actual == expected, f"{key} 为 {actual}，预期 {expected}")


def check_source(path):
    signature = b"Kaydara FBX Binary  \x00\x1a\x00" if path.suffix == ".fbx" else b"\x89PNG\r\n\x1a\n"
    check(path.is_file(), f"缺少 {path}。请先完整解压资源包，保留目录结构。")
    with path.open("rb") as f:
        check(f.read(len(signature)) == signature, f"文件头异常，需重新解压 {path}")


def sources():
    mesh = SOURCE / "Mesh/SK_Rasp.fbx"
    animations = []
    check_source(mesh)
    for group, names in KEYS.items():
        for name, keys in names.items():
            for suffix in (("", "_RM") if name in ROOT_MOTION else ("",)):
                path = SOURCE / "Animations" / group / f"AS_Rasp_{name}{suffix}.fbx"
                check_source(path)
                animations.append((path, keys, name in LOOPS))
    return mesh, animations


def options(skeleton=None, name=""):
    """Override per-user FBX defaults on these transient import settings only."""
    anim = skeleton is not None
    kind = (ue.FBXImportType.FBXIT_ANIMATION if anim
            else ue.FBXImportType.FBXIT_SKELETAL_MESH)
    ui = ue.FbxImportUI()
    put(ui, automated_import_should_detect_type=False, import_as_skeletal=True,
        import_mesh=not anim, import_animations=anim, import_textures=False,
        import_materials=False, create_physics_asset=False, skeleton=skeleton,
        override_full_name=True, override_animation_name=name,
        original_import_type=kind, mesh_type_to_import=kind)
    sm = ui.get_editor_property("skeletal_mesh_import_data")
    seq = ui.get_editor_property("anim_sequence_import_data")
    for data in (sm, seq):
        put(data, convert_scene=False, convert_scene_unit=False, force_front_x_axis=False,
            import_uniform_scale=1.0, import_rotation=ue.Rotator(0, 0, 0),
            import_translation=ue.Vector(0, 0, 0))
    put(sm, import_content_type=ue.FBXImportContentType.FBXICT_ALL,
        import_mesh_lo_ds=False, use_t0_as_ref_pose=False, update_skeleton_reference_pose=False,
        import_morph_targets=False, transform_vertex_to_absolute=True, bake_pivot_in_vertex=False,
        normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    put(seq, animation_length=ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        import_bone_tracks=True, import_custom_attribute=False, remove_redundant_keys=False,
        use_default_sample_rate=True, custom_sample_rate=30)
    return ui


def fresh_folder(editor):
    if ue.SystemLibrary.get_console_variable_bool_value(INTERCHANGE):
        ue.log("[Rasp] 检测到 Interchange。将指定 FbxFactory 并核对实际返回的导入类型。")
    registry = ue.AssetRegistryHelpers.get_asset_registry()
    if registry.is_loading_assets():
        raise StopImport("资源注册表仍在扫描，完成后再运行。尚未建立目录。")
    disk = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir()))
    occupied = {p.name.casefold() for p in disk.iterdir()}
    for i in range(1, 10001):
        base = "Rasp" if i == 1 else f"Rasp_{i:02d}"
        folder = "/Game/" + base
        if (any((base + ext).casefold() in occupied for ext in ("", ".uasset", ".umap"))
                or editor.does_directory_exist(folder) or editor.does_asset_exist(folder)
                or registry.get_assets_by_path(folder, True)):
            continue
        if not editor.make_directory(folder) or editor.list_assets(folder, True):
            raise StopImport("无法确认新目录为空，停止导入 " + folder)
        return folder
    raise StopImport("未找到可用的空目录。")


class Batch:
    def __init__(self):
        self.editor = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
        self.tools = ue.AssetToolsHelpers.get_asset_tools()
        self.root = fresh_folder(self.editor)
        self.failed = []
        self.warnings = []
        ue.log("[Rasp] 新建目录 " + self.root)

    def warn(self, message):
        self.warnings.append(message)
        ue.log_warning("[Rasp] " + message)

    def unused(self, folder, stem):
        asset = folder + "/" + stem
        if not folder.startswith(self.root + "/") or self.editor.does_asset_exist(asset):
            raise StopImport("目标路径越界或已被占用 " + asset)
        return asset + "." + stem

    def guard(self, obj, folder, expected=None):
        actual = obj.get_path_name()
        if (not actual.startswith(self.root + "/" + folder + "/")
                or (expected is not None and actual != expected)):
            raise StopImport(f"返回路径异常 {actual}。预期 {expected or folder}，停止写入。")

    def save(self, obj, folder):
        self.guard(obj, folder)
        check(self.editor.save_loaded_asset(obj, False),
              "保存失败，检查内容目录权限与源代码管理状态 " + obj.get_path_name())

    def load(self, path, folder, cls, ui=None):
        dest = self.root + "/" + folder
        expected = self.unused(dest, path.stem)
        task = ue.AssetImportTask()
        task.async_ = False
        put(task, filename=path.as_posix(), destination_name=path.stem, destination_path=dest,
            automated=True, replace_existing=False, replace_existing_settings=False, save=False)
        if ui is not None:
            put(task, factory=ue.FbxFactory(), options=ui)
        self.tools.import_asset_tasks([task])
        objects = list(task.get_objects() or ())
        # Some importers report the asset paths without returning live objects.
        if not objects and expected in task.get_editor_property("imported_object_paths"):
            loaded = self.editor.load_asset(expected)
            if loaded is not None:
                objects.append(loaded)
        for obj in objects:
            if (ui is not None and isinstance(obj, ue.Skeleton)
                    and obj == ui.get_editor_property("skeleton")):
                self.guard(obj, "Mesh")
                continue
            self.guard(obj, folder)
        matches = [o for o in objects if isinstance(o, cls)]
        check(len(matches) == 1, f"未取得唯一 {cls.__name__}，检查 Output Log 中的导入错误。"
              + (LEGACY_HELP if ui is not None else ""))
        obj = matches[0]
        if ui is not None:
            data = obj.get_editor_property("asset_import_data")
            if not isinstance(data, ue.FbxAssetImportData):
                raise StopImport("未使用传统 FBX 导入器。" + LEGACY_HELP)
            try:
                check_props(data, convert_scene=False, convert_scene_unit=False,
                            force_front_x_axis=False, import_uniform_scale=1.0)
            except RuntimeError as exc:
                raise StopImport("实际 FBX 坐标或比例设置异常。" + str(exc) + "。" + LEGACY_HELP) from exc
        self.guard(obj, folder, expected)
        return obj

    def mesh(self, path):
        mesh = self.load(path, "Mesh", ue.SkeletalMesh, options())
        check_props(mesh.get_editor_property("asset_import_data"),
                    normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        skeleton = mesh.get_editor_property("skeleton")
        check(isinstance(skeleton, ue.Skeleton), "主网格没有有效骨架")
        self.guard(skeleton, "Mesh")
        self.save(skeleton, "Mesh")
        self.save(mesh, "Mesh")
        return mesh, skeleton

    def lod(self, mesh, index):
        path = SOURCE / f"Mesh/LODs/SK_Rasp_LOD{index}.fbx"
        check_source(path)
        api = ue.SkeletalMeshEditorSubsystem
        check(api.get_lod_count(mesh) == index, "只能按顺序追加 LOD，已有层级不会被覆盖")
        check(api.import_lod(mesh, index, path.as_posix()) == index
              and api.get_lod_count(mesh) == index + 1, "层级数量或导入返回值异常")
        self.save(mesh, "Mesh")
        settings = api.get_lod_build_settings(mesh, index)
        check_props(settings, recompute_normals=False, recompute_tangents=False)

    def texture(self, kind):
        path = SOURCE / f"Textures/T_Rasp_{kind}.png"
        check_source(path)
        tex = self.load(path, "Textures", ue.Texture2D)
        c = ue.TextureCompressionSettings
        compression = {"BaseColor": c.TC_DEFAULT, "Normal_DX": c.TC_NORMALMAP}.get(kind, c.TC_MASKS)
        config = dict(compression_settings=compression, srgb=kind == "BaseColor",
                      flip_green_channel=False, virtual_texture_streaming=False)
        put(tex, **config)
        check_props(tex, **config)
        self.save(tex, "Textures")
        return tex

    def material(self, mesh, textures):
        check(all(k in textures for k in TEXTURES[:3]), "缺少主贴图，请先核对前三张贴图")
        folder = self.root + "/Materials"
        expected = self.unused(folder, "M_Rasp")
        mat = self.tools.create_asset("M_Rasp", folder, ue.Material, ue.MaterialFactoryNew())
        check(isinstance(mat, ue.Material), "材质创建失败")
        self.guard(mat, "Materials", expected)
        lib, prop, mode = ue.MaterialEditingLibrary, ue.MaterialProperty, ue.MaterialSamplerType
        lib.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        for key, y, sampler, output in (
                ("BaseColor", -400, mode.SAMPLERTYPE_COLOR, prop.MP_BASE_COLOR),
                ("Normal_DX", -90, mode.SAMPLERTYPE_NORMAL, prop.MP_NORMAL),
                ("ORM", 220, mode.SAMPLERTYPE_MASKS, None)):
            node = lib.create_material_expression(mat, ue.MaterialExpressionTextureSample, -740, y)
            put(node, texture=textures[key], sampler_type=sampler)
            if output is not None:
                check(lib.connect_material_property(node, "", output), f"{key} 连接失败")
                continue
            # Explicit masks avoid relying on engine-specific names for texture output pins.
            for i, target in enumerate((prop.MP_AMBIENT_OCCLUSION, prop.MP_ROUGHNESS, prop.MP_METALLIC)):
                mask = lib.create_material_expression(mat, ue.MaterialExpressionComponentMask, -360, y + i*125)
                put(mask, r=i == 0, g=i == 1, b=i == 2, a=False)
                check(lib.connect_material_expressions(node, "", mask, "")
                      and lib.connect_material_property(mask, "", target), f"ORM 通道 {i} 连接失败")
        lib.recompile_material(mat)
        self.save(mat, "Materials")
        slots = list(mesh.get_editor_property("materials"))
        check(len(slots) == 1, f"网格有 {len(slots)} 个槽，请手动指定 M_Rasp")
        put(slots[0], material_interface=mat)
        put(mesh, materials=slots)
        check_props(mesh.get_editor_property("materials")[0], material_interface=mat)
        self.save(mesh, "Mesh")

    def animation(self, path, keys, loop, skeleton):
        group = "Animations/" + path.parent.name
        seq = self.load(path, group, ue.AnimSequence, options(skeleton, path.stem))
        check_props(seq, skeleton=skeleton)
        check(abs(seq.get_play_length() * 30 - (keys - 1)) < 0.01, "时长与源文件不符")
        check_props(seq, number_of_sampled_keys=keys)
        config = dict(enable_root_motion=path.stem.endswith("_RM"), force_root_lock=False, loop=loop)
        put(seq, **config)
        check_props(seq, **config)
        self.save(seq, group)

    def run(self, path, animations, progress):
        def step(label):
            if progress.should_cancel():
                raise StopImport("用户取消。保留已保存的资源。")
            progress.enter_progress_frame(1, label)

        def optional(label, action, *args):
            step(label)
            try:
                return action(*args)
            except StopImport:
                raise
            except Exception as exc:
                self.warn(f"{label} 未通过检查，请按 Automation_zh.md 手动核对。{exc}")
                return None

        step(path.name)
        mesh, skeleton = self.mesh(path)
        for i in (1, 2):
            optional(f"LOD{i}", self.lod, mesh, i)
        textures = {}
        for key in TEXTURES:
            tex = optional("T_Rasp_" + key, self.texture, key)
            if tex is not None:
                textures[key] = tex
        optional("M_Rasp", self.material, mesh, textures)
        for anim, keys, loop in animations:
            step(anim.name)
            try:
                self.animation(anim, keys, loop, skeleton)
            except StopImport:
                raise
            except Exception as exc:
                self.failed.append(anim.name)
                ue.log_error(f"[Rasp] {anim.name} 导入或核验失败。{exc}")
        self.save(skeleton, "Mesh")
        count = len(animations) - len(self.failed)
        report = f"[Rasp] {self.root} | 动画通过 {count}/{len(animations)} | 可选项警告 {len(self.warnings)}"
        if self.failed:
            raise StopImport(report + " | 待检查 " + ", ".join(self.failed))
        (ue.log_warning if self.warnings else ue.log)(report)


def main():
    batch = None
    try:
        mesh, animations = sources()
        batch = Batch()
        with ue.ScopedSlowTask(8 + len(animations), "导入溺声 / Rasp") as progress:
            progress.make_dialog(True)
            batch.run(mesh, animations, progress)
    except Exception as exc:
        root = "" if batch is None else f" 已创建 {batch.root}。保留已导入内容。"
        ue.log_error(f"[Rasp] 停止。{exc}{root}")
        return False
    return True


if __name__ == "__main__":
    main()
