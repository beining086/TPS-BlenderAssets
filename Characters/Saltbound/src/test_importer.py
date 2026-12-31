"""Python control flow smoke tests only. This does not emulate the UE editor."""
import sys, tempfile, runpy, json
from unittest.mock import Mock
from pathlib import Path
Path("work/qa").mkdir(parents=True,exist_ok=True)
ue=Mock()
ue.AssetToolsHelpers.get_asset_tools.return_value=tools=Mock()
class Obj:
    def __init__(self,**props): self.props=props
    def get_editor_property(self,k): return self.props.get(k)
    def set_editor_property(self,k,v): self.props[k]=v
    def get_objects(self):return self.objects
class FbxImportUI(Obj):
    def __init__(self): super().__init__(skeletal_mesh_import_data=Obj(),anim_sequence_import_data=Obj())
class SkeletalMesh(Obj): pass
class Texture2D(Obj): pass
class AnimSequence(Obj):
    def get_play_length(self): return 3.
ue.AssetImportTask=Obj
ue.SkeletalMesh=SkeletalMesh
ue.AnimSequence=AnimSequence
ue.Texture2D=Texture2D
ue.FbxImportUI=FbxImportUI
LIB=ue.EditorAssetLibrary
LIB.does_directory_exist.return_value=False
LIB.save_directory.return_value=True
ue.MaterialEditingLibrary.create_material_expression.side_effect=lambda *args: Obj()
ue.MaterialEditingLibrary.connect_material_property.return_value=True
ue.SystemLibrary.get_engine_version.return_value='5.5.2'
state={'cvar':1}
ue.SystemLibrary.get_console_variable_int_value.side_effect=lambda key:state['cvar']
def change(world,cmd):state['cvar']=int(cmd.split(' ')[1])
ue.SystemLibrary.execute_console_command.side_effect=change
skeleton=Mock()
mesh=SkeletalMesh(skeleton=skeleton,materials=[Obj()])
clips=[]
def tasks(seq):
    task=seq[0]
    assert task.props['destination_path'].startswith('/Game/SaltboundV2/')
    assert task.props['replace_existing']==False
    if task.props['filename'].endswith(".png"):
        if task.props['filename'].endswith("ORM.png"):
            task.set_editor_property("imported_object_paths",["test_texture"])
            LIB.load_asset.return_value=Texture2D()
            task.objects=[]
        else: task.objects=[Texture2D()]
    elif task.props['options'].props['import_mesh']:task.objects=[mesh]
    else:
        assert task.props['options'].props['skeleton']==skeleton
        clip=AnimSequence(skeleton=skeleton)
        task.objects=[clip];clips.append(clip)
tools.import_asset_tasks.side_effect=tasks
sys.modules['unreal']=ue
m=runpy.run_path('UE5/Import_Saltbound.py')
with tempfile.TemporaryDirectory(dir="work/qa") as temp:
    folder=Path(temp)
    m['main'].__globals__['SOURCE']=folder
    for f in ('Mesh/SK_Saltbound.fbx','Textures/T_Saltbound_BaseColor.png','Textures/T_Saltbound_Normal.png','Textures/T_Saltbound_ORM.png','Animations/AS_Saltbound_Idle.fbx','Docs/Animations.json'):
        (folder/f).parent.mkdir(exist_ok=True)
        (folder/f).touch()
    (folder/'Docs/Animations.json').write_text(json.dumps({"AS_Saltbound_Idle":{"frames":91}}))
    m["main"]()
    assert state["cvar"]==1 and mesh.props['materials'][0].props["material_interface"] is not None
    assert len(clips)==1 and clips[0].props["enable_root_motion"]==False
    assert ue.MaterialEditingLibrary.connect_material_property.call_count==5
    ue.MaterialEditingLibrary.connect_material_property.return_value=False
    try:m["main"]()
    except RuntimeError as err:assert "wiring" in str(err)
    else:raise AssertionError("invalid connection must stop")
    assert state["cvar"]==1
    LIB.does_directory_exist.return_value=True
    LIB.list_assets.return_value=["/Game/SaltboundV2/Test"]
    try:m["main"]()
    except RuntimeError as err:assert "empty" in str(err)
    else:raise AssertionError("refuse overlay")
    print('Python mock: preflight, import flow, no root motion, material channels, cvar restore on failure, and overwrite guard passed.')
