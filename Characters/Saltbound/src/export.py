"""Build the packed .blend and standalone UE FBXs with Blender 4.3."""
import sys,os,json,math
from pathlib import Path
import numpy as np
import bpy,mathutils
sys.path.insert(0,os.path.abspath('src'))
import rig, motion
path=Path('UE5').resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
scene.render.fps=30
scene.render.fps_base=1
arm=rig.build()
d=np.load('work/sculpt.npz')
P,F,G,U,N=[d[x] for x in ('P','F','G','U','names')]
me=bpy.data.meshes.new('SK_Saltbound')
me.from_pydata(P.tolist(),[],F.tolist(),shade_flat=False)
assert not me.validate(verbose=True)
me.update()
uv=me.uv_layers.new(name='UV0');uv.data.foreach_set('uv',U.ravel())
mesh=bpy.data.objects.new('SK_Saltbound',me);scene.collection.objects.link(mesh)
for i,name in enumerate(N):
    g=mesh.vertex_groups.new(name=str(name))
    for j in np.flatnonzero(G[:,i]):
        g.add([int(j)],float(G[j,i]),'REPLACE')
mesh.parent=arm
mesh.modifiers.new('Skeleton','ARMATURE').object=arm
mat=bpy.data.materials.new('M_Saltbound')
mat.use_nodes=True
me.materials.append(mat)
tree=mat.node_tree
pr=tree.nodes.get("Principled BSDF")
pr.location=(380,470)
tree.nodes.get("Material Output").location=(745,478)
def node(what,x,y):
    n=tree.nodes.new('ShaderNode'+what);n.location=x,y;return n
def link(a,b):tree.links.new(a,b)
for i,s in enumerate(['BaseColor','ORM','Normal']):
    im=bpy.data.images.load(str(path/'Textures'/('T_Saltbound_'+s+'.png')))
    if i:im.colorspace_settings.name='Non-Color'
    im.pack()
    im.filepath='//Textures/'+im.name
    tex=node('TexImage',-730,470-i*395);tex.image=im;tex.label=s
    if i==0: link(tex.outputs[0],pr.inputs['Base Color'])
    if i==1:
        sep=node('SeparateColor',-335,80);link(tex.outputs[0],sep.inputs[0])
        link(sep.outputs[1],pr.inputs['Roughness'])
        link(sep.outputs[2],pr.inputs['Metallic'])
        sep.label='R   AO     G   Roughness     B   Metal'
    if i==2:
        rgb=node('RGBCurve',-385,-330)
        rgb.label='DirectX to OpenGL'
        green=rgb.mapping.curves[1];green.points[0].location=(0,1);green.points[1].location=(1,0);rgb.mapping.update()
        bump=node('NormalMap',-28,-305);bump.space='TANGENT'
        link(tex.outputs[0],rgb.inputs['Color']);link(rgb.outputs[0],bump.inputs[1]);link(bump.outputs[0],pr.inputs['Normal'])
def select(geo=None):
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True);bpy.context.view_layer.objects.active=arm
    if geo:geo.select_set(True)
    bpy.context.view_layer.update()
def fbx(dest,geometry=None):
    select(geometry)
    if '--blend-only' in sys.argv:return
    if '--lod-only' in sys.argv and 'LOD2' not in dest.stem:return
    assert 'FINISHED' in bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,
        object_types={'ARMATURE','MESH'} if geometry else {'ARMATURE'},global_scale=1.,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',bake_space_transform=False,
        add_leaf_bones=False,use_armature_deform_only=False,mesh_smooth_type='FACE',use_tspace=True,
        bake_anim=not geometry,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_step=1.,
        bake_anim_simplify_factor=0.,path_mode='STRIP',embed_textures=False,use_mesh_modifiers=True)
fbx(path/'Mesh/SK_Saltbound.fbx',mesh)
lods={0:len(F)}
(path/'Optional_LODs').mkdir(exist_ok=True)
for i,ratio in enumerate([.49,.223],1):
    obj=mesh.copy();obj.data=mesh.data.copy();scene.collection.objects.link(obj);obj.name='SK_Saltbound_LOD%d'%i
    select(obj);arm.select_set(False);bpy.context.view_layer.objects.active=obj
    mod=obj.modifiers.new('Budget','DECIMATE')
    mod.ratio=ratio;mod.use_collapse_triangulate=True
    bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.validate(verbose=False);obj.data.update()
    bpy.ops.object.vertex_group_limit_total(limit=4,group_select_mode='ALL')
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    lods[i]=len(obj.data.polygons)
    fbx(path/('Optional_LODs/SK_Saltbound_LOD%d.fbx'%i),obj)
    data=obj.data;bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(data)
print('lods',lods,flush=True)
json.dump(lods,open('work/lods.json','w'))
if '--lod-only' in sys.argv:sys.exit(0)
select()
meta=motion.build(arm)
assert {n.removeprefix("AS_Saltbound_") for n in meta}==set('Idle Search Haul Alert Walk Limp Run Backpedal StrafeL StrafeR TurnL TurnR Swipe Slam Bite DeathFront'.split())
assert {n.removeprefix("AS_Saltbound_") for n,d in meta.items() if d['hits']}=={'Swipe','Slam','Bite'}
json.dump(meta,open(path/'Docs/Animations.json','w'),indent=2,ensure_ascii=False)
for k,info in meta.items():
    # Place an unsampled rest key before the range to preserve FBX bind transforms.
    act=bpy.data.actions[k].copy();act.use_fake_user=False
    arm.animation_data_create().action=act
    scene.frame_start=0;scene.frame_end=info['frames']-1
    for c in act.fcurves:
        for pt in c.keyframe_points:pt.co.x-=1
        value=float(c.data_path.endswith('scale') or (c.data_path.endswith('rotation_quaternion') and c.array_index==0))
        c.keyframe_points.insert(-1,value);c.update()
    scene.frame_set(-1)
    fbx(path/'Animations'/(k+'.fbx'))
    arm.animation_data.action=None
    bpy.data.actions.remove(act)
    src=bpy.data.actions[k]
    src.use_frame_range=True
    src.frame_start=1
    src.frame_end=info['frames']
    src.use_cyclic=bool(info['loop'])
    for a,b in info['hits']:
        src.pose_markers.new('Strike in').frame=a;src.pose_markers.new('Strike out').frame=b
    for t,s in info['steps']:src.pose_markers.new('Contact '+s.upper()).frame=t
active='AS_Saltbound_Idle'
arm.animation_data.action=bpy.data.actions[active]
scene.frame_start=1;scene.frame_end=meta[active]['frames'];scene.frame_set(1)
arm.show_in_front=False
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.world=bpy.data.worlds.new('Grey studio')
scene.world.color=(.27,.28,.30)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.clip_start=.1;sp.clip_end=5000
            sp.region_3d.view_distance=325
            sp.region_3d.view_location=(0,-4,95)
            sp.region_3d.view_rotation=mathutils.Euler((math.radians(87),0,math.radians(-21)),'XYZ').to_quaternion()
            sp.overlay.show_overlays=False;sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
            sp.shading.light='STUDIO';sp.shading.show_cavity=True
        if area.type=='DOPESHEET_EDITOR' and screen.name=='Layout':
            area.spaces.active.mode='ACTION'
            area.spaces.active.show_markers=True
            area.spaces.active.show_pose_markers=True
tree.nodes.active=next(n for n in tree.nodes if n.label=='BaseColor')
select()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('Saltbound_V2.blend'),compress=True)
print('Saved complete build',len(meta),flush=True)
