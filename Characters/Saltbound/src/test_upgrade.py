"""Control-flow checks. No Unreal Editor runtime or FBX import emulation."""
import ast,hashlib,json,runpy,shutil,sys,tempfile
from pathlib import Path
Path("work/qa").mkdir(parents=True,exist_ok=True)
from unittest.mock import Mock
sys.path.insert(0,'src')
import rig
target=Path('UE5/Import_Animations_Only.py')
ast.parse(target.read_text(),feature_version=(3,9))
ue=Mock()
class Object:
    def __init__(self,**options):self.options=options
    def set_editor_property(self,key,value): self.options[key]=value
    def get_editor_property(self,key):return self.options[key]
class AssetImportTask(Object):
    def get_objects(self):return self.options.get('objects',[])
class FbxImportUI(Object):
    def __init__(self): super().__init__(skeletal_mesh_import_data=Object(),anim_sequence_import_data=Object())
class Skeleton(Object):
    def get_reference_pose(self):return self
    def get_bone_names(self):return self.options['names']
    def get_path_name(self):return '/Game/Saltbound/Mesh/SK_Saltbound_Skeleton.SK_Saltbound_Skeleton'
class AnimSequence(Object):
    def get_play_length(self):return self.options['duration']
    def get_path_name(self):return self.options['path']
ue.Skeleton=Skeleton
ue.AssetImportTask=AssetImportTask
ue.AnimSequence=AnimSequence
ue.FbxImportUI=FbxImportUI
sys.modules["unreal"]=ue
main=runpy.run_path(str(target))["main"]
g=main.__globals__
default=g['DEST']
names=set(rig.joints())
assert names==g['BONES'] and len(names)==40
frames=json.loads(Path('UE5/Docs/Animations.json').read_text())
assert len(frames)==16
assert {k:v['frames'] for k,v in frames.items()}=={'AS_Saltbound_'+k:f for k,f in g['FRAMES'].items()}
assert all(c[1]==(frames[c[0].stem]['frames']-1)/30. for c in g['source_clips']())
asset_lib=ue.EditorAssetLibrary
tools=ue.AssetToolsHelpers.get_asset_tools.return_value
system=ue.SystemLibrary
skeleton=Skeleton(names=names)
selection=ue.EditorUtilityLibrary.get_selected_assets
def reset():
    global imported,saved,cvar,mode
    imported=[]
    saved=[]
    cvar=1
    mode='normal'
    selection.return_value=[skeleton]
    system.get_engine_version.return_value="5.5.3-Release"
    asset_lib.does_directory_exist.return_value=False
    asset_lib.does_asset_exist.return_value=False
    asset_lib.list_assets.return_value=[]
    g["DEST"]=default
    g["VERIFY_CHECKSUMS"]=True
def set_cvar(world,command):
    global cvar
    if mode!='locked': cvar=int(command[-1])
def tasks(items):
    assert len(items)==1
    task=items[0]
    q=task.options
    assert q['destination_path']==default and not q['save'] and not q['replace_existing'] and not q['replace_existing_settings']
    ui=q['options'].options
    assert not ui['import_mesh'] and ui['import_animations'] and ui['skeleton'] is skeleton
    assert not ui['skeletal_mesh_import_data'].options['update_skeleton_reference_pose']
    assert not ui['anim_sequence_import_data'].options['import_custom_attribute']
    assert not ui['create_physics_asset'] and not ui['import_materials'] and not ui['import_textures']
    k=q['destination_name'];path=default+'/'+k+'.'+k
    duration=(frames[k]['frames']-1)/30
    obj=AnimSequence(skeleton=skeleton,path=path,duration=duration)
    if mode=='wrong_skeleton':obj.options['skeleton']=Skeleton(names=names)
    if mode=='wrong_length':obj.options['duration']+=0.05
    if mode=='path':obj.options['path']+='_001'
    if mode=='no_result':q['imported_object_paths']=[]
    elif mode=='extra':q['objects']=[obj,Object()]
    elif mode=='fallback':
        q['imported_object_paths']=[path]
        asset_lib.load_asset.return_value=obj
    else:q['objects']=[obj]
    imported.append(obj)
def save(clip,only_if_is_dirty):
    assert clip in imported and len(imported)==16 and not clip.options["enable_root_motion"]
    assert not only_if_is_dirty
    saved.append(clip)
    return mode!='save_fail'
def fail(match,after=0):
    try:main()
    except RuntimeError as error:assert match in str(error),str(error)
    else:raise AssertionError("Expected "+match)
    assert cvar==1 and len(saved)==after
    print("Rejected",match)
system.get_console_variable_int_value.side_effect=lambda v:cvar
system.execute_console_command.side_effect=set_cvar
tools.import_asset_tasks.side_effect=tasks
asset_lib.save_loaded_asset.side_effect=save
reset()
with tempfile.TemporaryDirectory(dir="work/qa") as td:
    folder=Path(td); g['SOURCE']=folder
    fail("缺少 Animations")
    shutil.copytree('UE5/Animations',folder/'Animations')
    (folder/'Docs').mkdir()
    main()
    assert saved==imported and len(saved)==16 and cvar==1
    print("16 clips with embedded frame counts")
    reset()
    shutil.copy('UE5/Docs/Animations.json',folder/'Docs')
    hashes={str(p.relative_to(folder)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (folder/'Animations').glob('*.fbx')}
    manifest=folder/'Docs/SHA256.json'
    manifest.write_text(json.dumps(hashes))
    mode='fallback'
    main()
    assert saved==imported and len(saved)==16 and cvar==1
    print("16 clips with hashes, metadata, no get_objects results")
    reset()
    system.get_engine_version.return_value='5.4.4'
    ue.AssetImportTask=Object
    mode='fallback'
    main()
    assert len(saved)==16 and cvar==1
    ue.AssetImportTask=AssetImportTask
    print("16 clips with UE5.4 string and absent get_objects")
    reset()
    f=next((folder/'Animations').glob('*.fbx'))
    old=f.read_bytes()
    f.write_bytes(old+b'damaged')
    fail("缺少校验值")
    g['VERIFY_CHECKSUMS']=False
    main()
    assert len(saved)==16
    reset()
    f.write_bytes(old)
    f.rename(f.with_suffix('.bak'));fail('缺少 [')
    f.with_suffix('.bak').rename(f)
    extra=folder/'Animations/AS_Saltbound_Thrust.fbx';extra.touch()
    fail("多出 [");extra.unlink()
    for chosen in ([],[Object()],[skeleton,skeleton]):
        selection.return_value=chosen;fail('只选中一个')
    selection.return_value=[Skeleton(names=names-{'jaw'})];fail('40 个骨名')
    reset()
    for bad in ['/Game','/Game/../Foo','/Game/Saltbound/Animations','/Engine/Assets','/Game//Anim','/Game/Foo.fbx']:
        g['DEST']=bad;fail('首版' if 'Saltbound/' in bad else 'DEST')
    reset();asset_lib.does_asset_exist.return_value=True;fail("路径与已有资产")
    reset();asset_lib.does_directory_exist.return_value=True;asset_lib.list_assets.return_value=['Existing'];fail("已有内容")
    assert not imported
    for m,r in [('locked','无法切换'),('wrong_skeleton','错误的骨架'),('wrong_length','采样率'),('path','路径或名称'),('no_result','单独的 AnimSequence'),('extra','单独的 AnimSequence'),('save_fail','无法保存')]:
        reset();mode=m;fail(r,int(m=='save_fail'))
    assert skeleton.options=={'names':names}
    assert not asset_lib.delete_asset.called and not asset_lib.rename_asset.called and not asset_lib.save_directory.called
    print("Upgrade import tests passed (stub only).")

# The optional importer must use a separate folder and retain motion on the root.
optional=Path('Import_RootMotion.py')
if optional.is_file():
    ast.parse(optional.read_text(),feature_version=(3,9))
    ctx=runpy.run_path(str(optional))
    main=ctx['main']
    default=ctx['DEST']
    g=main.__globals__
    frames={}
    for module in ('RootMotion','StartsStops'):
        frames.update(json.loads(Path(module+'/Docs/Readback.json').read_text())['clips'])
    assert len(frames)==12
    ue.RootMotionRootLock.ANIM_FIRST_FRAME=1
    def save_root(clip,only_if_is_dirty):
        assert not only_if_is_dirty and len(imported)==12
        props=clip.options
        assert props['enable_root_motion'] and props['root_motion_root_lock']==1
        assert not props['force_root_lock'] and clip in imported
        saved.append(clip)
        return mode!='save_fail'
    asset_lib.save_loaded_asset.side_effect=save_root
    for m in ('normal','fallback'):
        reset();mode=m;main()
        assert len(saved)==12 and saved==imported and cvar==1
    reset()
    asset_lib.does_directory_exist.return_value=True
    asset_lib.list_assets.return_value=['Existing']
    fail('已有内容')
    assert not imported
    for m,r in [('wrong_skeleton','错误的骨架'),('wrong_length','采样率'),('path','路径或名称'),
                ('no_result','单独的 AnimSequence'),('save_fail','无法保存')]:
        reset();mode=m;fail(r,int(m=='save_fail'))
    reset();ue.RootMotionRootLock.ANIM_FIRST_FRAME=None
    fail('Anim First Frame')
    assert not imported
    ue.RootMotionRootLock.ANIM_FIRST_FRAME=1
    with tempfile.TemporaryDirectory(dir="work/qa") as td:
        base=Path(td); g['BASE']=base
        (base/'UE5').mkdir()
        shutil.copyfile(target,base/target)
        for module in ('RootMotion','StartsStops'):
            shutil.copytree(module,base/module)
        clip=next((base/'StartsStops/Animations').glob('*.fbx'))
        clip.write_bytes(clip.read_bytes()+b'damaged')
        fail('帧数或内容')
        assert not imported
    assert not asset_lib.delete_asset.called and not asset_lib.save_directory.called
    print('Optional 12-clip Root Motion tests passed (stub only).')
