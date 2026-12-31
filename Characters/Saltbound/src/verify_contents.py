"""Check the object list in the entire delivery. Run on Saltbound_V2.blend."""
from pathlib import Path
from collections import Counter
import sys, json, hashlib
import bpy
from io_scene_fbx import parse_fbx
sys.path.insert(0,str(Path('src').resolve()))
from rig import joints

def digest(item):
    return hashlib.sha256(item).hexdigest()

D=bpy.data
assert set((ob.name,ob.type)for ob in D.objects)=={('Armature','ARMATURE'),('SK_Saltbound','MESH')}
assert not (D.lights or D.cameras or D.particles or D.libraries or D.texts)
assert not D.objects['SK_Saltbound'].particle_systems
assert len(D.objects['SK_Saltbound'].modifiers)==1
assert D.objects['SK_Saltbound'].modifiers[0].type=='ARMATURE'
assert len(D.images)==3
maps={}
for im in D.images:
    disk=Path('UE5/Textures')/im.name
    assert disk.is_file() and im.packed_file and tuple(im.size)==(4096,4096)
    maps[im.name]=digest(im.packed_file.data)
    assert maps[im.name]==digest(disk.read_bytes())
catalog=json.loads(Path('UE5/Docs/Animations.json').read_text())
assert set(catalog)==set(D.actions.keys()) and len(catalog)==16
for package in ('Cinematic/Encounter_Action.blend','StartsStops/StartsStops_Actions.blend'):
    with D.libraries.load(str(Path(package).resolve()),link=False) as (src,dst):
        assert not (src.objects or src.meshes or src.cameras or src.lights or src.scenes or src.images)
        assert len(src.actions)==(1 if package.startswith('Cinematic') else 4)
summary=dict(reader=bpy.app.version_string,character_objects=['Armature','SK_Saltbound'],
             materials=len(D.materials),textures=maps,actions=len(catalog),files={})
for directory,total in (('UE5',19),('RootMotion',8),('StartsStops',4),('Cinematic',1)):
    items=sorted(Path(directory).rglob('*.fbx'))
    assert len(items)==total
    for p in items:
        tree,ver=parse_fbx.parse(str(p))
        assert ver==7400
        objects=next(k for k in tree.elems if k.id==b'Objects')
        kinds=Counter(x.id for x in objects.elems)
        models={x.props[1].split(b'\0')[0].decode():x.props[2].decode() for x in objects.elems if x.id==b'Model'}
        assert len(models)==kinds[b'Model']
        ismesh=p.stem.startswith('SK_')
        assert sorted(k for k,v in models.items() if v=='LimbNode')==sorted(joints())
        assert models['Armature']=='Null' and len(models)==41+ismesh
        assert not set(models.values())-{'LimbNode','Mesh','Null'}
        assert all(x.props[2] in (b'LimbNode',b'Null') for x in objects.elems if x.id==b'NodeAttribute')
        assert kinds[b'AnimationStack']==kinds[b'AnimationLayer']==(0 if ismesh else 1)
        assert kinds[b'Geometry']==int(ismesh)
        if ismesh:
            assert list(models.values()).count('Mesh')==1 and kinds[b'Material']==1
        else:
            assert not set(kinds)-{b'AnimationStack',b'AnimationLayer',b'AnimationCurve',
                      b'AnimationCurveNode',b'NodeAttribute',b'Model'}
        summary['files'][p.as_posix()]={'models':len(models),'bones':40,'meshes':int(ismesh),
            'actions':kinds[b'AnimationStack'],'sha256':digest(p.read_bytes())}
out=Path('work/qa/Contents.json')
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(summary,indent=2)+'\n')
print('Checked',len(summary['files']),'FBX files, 3 Blender libraries, 3 packed 4096 maps.')
