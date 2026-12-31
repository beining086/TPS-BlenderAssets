"""Run from Unreal Editor's Execute Python Script menu after extracting the package.

Targets UE 5.5's legacy FbxFactory. Requires Python Editor Script Plugin and
Editor Scripting Utilities. This script never deletes or replaces project assets.
See Docs/Import_zh.md for the manual workflow and troubleshooting.
"""
import json
from pathlib import Path
import re

import unreal as ue


SOURCE = Path(__file__).resolve().parent
DEST = "/Game/SaltboundV2"  # Choose an empty content folder.
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
LIB = ue.EditorAssetLibrary
MAT = ue.MaterialEditingLibrary
CVAR = "Interchange.FeatureFlags.Import.FBX"


def set_props(obj, **props):
    for key, value in props.items():
        obj.set_editor_property(key, value)
    return obj


def import_one(path, folder, expected_class, options=None):
    task = set_props(
        ue.AssetImportTask(),
        automated=True,
        filename=str(path),
        destination_path=DEST + "/" + folder,
        destination_name=path.stem,
        replace_existing=False,
        save=False,
    )
    if options is not None:
        set_props(task, factory=ue.FbxFactory(), options=options)
    TOOLS.import_asset_tasks([task])
    imported = (task.get_objects() or []) if hasattr(task, "get_objects") else []
    matches = [o for o in imported if isinstance(o, expected_class)]
    if not matches:
        # Some versions expose Interchange results only through soft paths.
        resolved = [LIB.load_asset(s) for s in task.get_editor_property("imported_object_paths")]
        matches = [o for o in resolved if isinstance(o, expected_class)]
    if len(matches) != 1:
        raise RuntimeError("Expected one {} from {}. See Output Log.".format(
            expected_class.__name__, path.name))
    return matches[0]


def fbx_options(skeleton=None, name=""):
    anim = skeleton is not None
    kind = (ue.FBXImportType.FBXIT_ANIMATION if anim
            else ue.FBXImportType.FBXIT_SKELETAL_MESH)
    ui = set_props(
        ue.FbxImportUI(),
        automated_import_should_detect_type=False,
        import_as_skeletal=True,
        import_mesh=not anim,
        import_animations=anim,
        import_materials=False,
        import_textures=False,
        create_physics_asset=not anim,
        original_import_type=kind,
        mesh_type_to_import=kind,
        override_full_name=True,
        skeleton=skeleton,
    )
    if anim:
        set_props(ui, override_animation_name=name)
        data = ui.get_editor_property("anim_sequence_import_data")
        set_props(data, import_bone_tracks=True, use_default_sample_rate=True,
                  animation_length=ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    else:
        data = ui.get_editor_property("skeletal_mesh_import_data")
        set_props(data, use_t0_as_ref_pose=False, update_skeleton_reference_pose=False,
                  normal_generation_method=ue.FBXNormalGenerationMethod.MIKK_T_SPACE,
                  normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    set_props(data, convert_scene=True, convert_scene_unit=True, force_front_x_axis=False,
              import_translation=ue.Vector(0, 0, 0), import_rotation=ue.Rotator(0, 0, 0),
              import_uniform_scale=1.0)
    return ui


def make_material(paths):
    material = TOOLS.create_asset("M_Saltbound", DEST + "/Materials",
                                  ue.Material, ue.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not create M_Saltbound.")
    tc, st, mp = ue.TextureCompressionSettings, ue.MaterialSamplerType, ue.MaterialProperty
    layout = [
        ("BaseColor", tc.TC_DEFAULT, st.SAMPLERTYPE_COLOR, [("", mp.MP_BASE_COLOR)]),
        ("Normal", tc.TC_NORMALMAP, st.SAMPLERTYPE_NORMAL, [("", mp.MP_NORMAL)]),
        ("ORM", tc.TC_MASKS, st.SAMPLERTYPE_MASKS,
         [("R", mp.MP_AMBIENT_OCCLUSION), ("G", mp.MP_ROUGHNESS), ("B", mp.MP_METALLIC)]),
    ]
    for index, (suffix, compression, sampler, outputs) in enumerate(layout):
        tex = import_one(paths[suffix], "Textures", ue.Texture2D)
        set_props(tex, virtual_texture_streaming=False, compression_settings=compression,
                  srgb=(suffix == "BaseColor"), flip_green_channel=False)
        sample = MAT.create_material_expression(material, ue.MaterialExpressionTextureSample,
                                                -520, index * 330 - 220)
        set_props(sample, texture=tex, sampler_type=sampler)
        for channel, target in outputs:
            linked = MAT.connect_material_property(sample, channel, target)
            if not linked and not channel:
                linked = MAT.connect_material_property(sample, "RGB", target)
            if not linked:
                raise RuntimeError("Material wiring failed at {} {}".format(suffix, channel))
    MAT.set_material_usage(material, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MAT.recompile_material(material)
    return material


def fill(mesh_path, tex_paths, clips, info):
    mesh = import_one(mesh_path, "Mesh", ue.SkeletalMesh, fbx_options())
    skeleton = mesh.get_editor_property("skeleton")
    if not skeleton:
        raise RuntimeError("Skeletal mesh import did not create a Skeleton.")
    slots = list(mesh.get_editor_property("materials"))
    if len(slots) != 1:
        raise RuntimeError("Expected exactly one material slot on " + mesh.get_name())
    set_props(slots[0], material_interface=make_material(tex_paths))
    set_props(mesh, materials=slots)
    for path in clips:
        clip = import_one(path, "Animations", ue.AnimSequence, fbx_options(skeleton, path.stem))
        if clip.get_editor_property("skeleton") != skeleton:
            raise RuntimeError("Unexpected Skeleton for " + path.name)
        set_props(clip, enable_root_motion=False)
        duration = clip.get_play_length()
        if duration <= 0.0:
            raise RuntimeError("Empty animation " + path.name)
        if info:
            expected = (info[path.stem]["frames"] - 1) / 30.0
            if abs(duration - expected) > 0.001:
                ue.log_warning("{} expected {:.3f}s, imported {:.3f}s".format(
                    path.stem, expected, duration))
    if not LIB.save_directory(DEST, only_if_is_dirty=False, recursive=True):
        raise RuntimeError("Some packages could not be saved. See Output Log.")
    ue.log("Saltbound | {} sequences | {} | {}".format(
        len(clips), skeleton.get_path_name(), DEST))


def main():
    mesh = SOURCE / "Mesh" / "SK_Saltbound.fbx"
    textures = {s: SOURCE / "Textures" / ("T_Saltbound_" + s + ".png")
                for s in ("BaseColor", "Normal", "ORM")}
    clips = sorted((SOURCE / "Animations").glob("AS_Saltbound_*.fbx"))
    metadata = SOURCE / "Docs" / "Animations.json"
    info = json.loads(metadata.read_text(encoding="utf-8-sig")) if metadata.is_file() else {}
    if not clips or not all(p.is_file() for p in [mesh, *textures.values()]):
        raise RuntimeError("Extract Mesh, Textures and Animations next to this script first.")
    if info and set(info) != {p.stem for p in clips}:
        raise RuntimeError("Animation files do not match Docs/Animations.json.")
    if (not DEST.startswith("/Game/") or not DEST[6:].strip("/")
            or (LIB.does_directory_exist(DEST) and LIB.list_assets(DEST))):
        raise RuntimeError("Choose a new empty /Game/... folder in DEST. No assets replaced.")

    # UE 5.5+ may route FBX to Interchange despite explicit legacy import options.
    # Only change the current editor session and restore the previous value on exit.
    version = re.match(r"(\d+)\.(\d+)", ue.SystemLibrary.get_engine_version())
    current = tuple(map(int, version.groups())) if version else (5, 5)
    toggle = current >= (5, 5) and ue.SystemLibrary.get_console_variable_int_value(CVAR) == 1
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world() if toggle else None
    try:
        if toggle:
            ue.SystemLibrary.execute_console_command(world, CVAR + " 0")
            if ue.SystemLibrary.get_console_variable_int_value(CVAR) != 0:
                raise RuntimeError("Legacy FBX could not be enabled. See Docs/Import_zh.md.")
        fill(mesh, textures, clips, info)
    finally:
        if toggle:
            ue.SystemLibrary.execute_console_command(world, CVAR + " 1")


if __name__ == "__main__":
    main()
