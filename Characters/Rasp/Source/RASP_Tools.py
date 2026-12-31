# -*- coding: utf-8 -*-
"""Rasp action picker and single-root FBX export for the supplied Blender 4.3 rig.

Open Rasp.blend. In the Scripting workspace, open this text and click Run Script.
The 3D View sidebar (N) gets a RASP tab for this session. No automatic startup,
preference changes, package installs, or file operations on registration.
"""
import math
import re
import tempfile
from pathlib import Path
import bpy
from mathutils import Matrix
from bpy.props import StringProperty, EnumProperty, BoolProperty

CATALOG = {'AS_Rasp_Idle': ('喘息与痉挛', 'Idle'),
 'AS_Rasp_IdleAlert': ('戒备喘息', 'Idle'),
 'AS_Rasp_Listen': ('循声偏头', 'Idle'),
 'AS_Rasp_Roar': ('提气嘶吼', 'Special'),
 'AS_Rasp_Walk': ('蹒跚前行', 'Locomotion'),
 'AS_Rasp_Walk_RM': ('蹒跚前行（根运动）', 'Locomotion'),
 'AS_Rasp_Limp': ('右腿拖行', 'Locomotion'),
 'AS_Rasp_Limp_RM': ('右腿拖行（根运动）', 'Locomotion'),
 'AS_Rasp_Backpedal': ('倒退', 'Locomotion'),
 'AS_Rasp_Backpedal_RM': ('倒退（根运动）', 'Locomotion'),
 'AS_Rasp_StrafeLeft': ('向左侧移', 'Locomotion'),
 'AS_Rasp_StrafeLeft_RM': ('向左侧移（根运动）', 'Locomotion'),
 'AS_Rasp_StrafeRight': ('向右侧移', 'Locomotion'),
 'AS_Rasp_StrafeRight_RM': ('向右侧移（根运动）', 'Locomotion'),
 'AS_Rasp_Run': ('急奔', 'Locomotion'),
 'AS_Rasp_Run_RM': ('急奔（根运动）', 'Locomotion'),
 'AS_Rasp_RushLow': ('低伏追逐', 'Locomotion'),
 'AS_Rasp_RushLow_RM': ('低伏追逐（根运动）', 'Locomotion'),
 'AS_Rasp_TurnLeft90': ('左转九十度', 'Locomotion'),
 'AS_Rasp_TurnLeft90_RM': ('左转九十度（根运动）', 'Locomotion'),
 'AS_Rasp_TurnRight90': ('右转九十度', 'Locomotion'),
 'AS_Rasp_TurnRight90_RM': ('右转九十度（根运动）', 'Locomotion'),
 'AS_Rasp_WalkStart': ('起步', 'Locomotion'),
 'AS_Rasp_WalkStart_RM': ('起步（根运动）', 'Locomotion'),
 'AS_Rasp_WalkStop': ('停步', 'Locomotion'),
 'AS_Rasp_WalkStop_RM': ('停步（根运动）', 'Locomotion'),
 'AS_Rasp_SwipeRight': ('右臂高扫', 'Attack'),
 'AS_Rasp_RakeLow': ('左臂低掠', 'Attack'),
 'AS_Rasp_DoubleRend': ('高低连撕', 'Attack'),
 'AS_Rasp_OverheadCrush': ('蓄力砸击', 'Attack'),
 'AS_Rasp_LungeBite': ('突进噬咬', 'Attack'),
 'AS_Rasp_LungeBite_RM': ('突进噬咬（根运动）', 'Attack'),
 'AS_Rasp_Pounce': ('低身跃扑', 'Attack'),
 'AS_Rasp_Pounce_RM': ('低身跃扑（根运动）', 'Attack'),
 'AS_Rasp_HitFront': ('正面受击', 'Reaction'),
 'AS_Rasp_HitBack': ('背后受击', 'Reaction'),
 'AS_Rasp_HitLeft': ('左侧受击', 'Reaction'),
 'AS_Rasp_HitRight': ('右侧受击', 'Reaction'),
 'AS_Rasp_HitHead': ('头部受击', 'Reaction'),
 'AS_Rasp_HitLegLeft': ('左腿中击', 'Reaction'),
 'AS_Rasp_HitLegRight': ('右腿中击', 'Reaction'),
 'AS_Rasp_StaggerBack': ('失衡踉跄后退', 'Reaction'),
 'AS_Rasp_StaggerBack_RM': ('失衡踉跄后退（根运动）', 'Reaction'),
 'AS_Rasp_DeathBack': ('后仰倒地', 'Death'),
 'AS_Rasp_DeathFront': ('跪落后前扑', 'Death'),
 'AS_Rasp_GetUpBack': ('仰卧撑地复起', 'Special'),
 'AS_Rasp_CrawlIdle': ('四足伏视', 'Idle'),
 'AS_Rasp_Crawl': ('四足追行', 'Locomotion'),
 'AS_Rasp_Crawl_RM': ('四足追行（根运动）', 'Locomotion'),
 'AS_Rasp_DropToCrawl': ('俯身伏地', 'Special'),
 'AS_Rasp_RiseFromCrawl': ('撑地起立', 'Special'),
 'AS_Rasp_CrawlRake': ('伏地左爪横掠', 'Attack'),
 'AS_Rasp_DeathCrawl': ('伏行失力倒地', 'Death'),
 'AS_Rasp_GetUpFront': ('俯卧撑起转伏姿', 'Special')}
REQUIRED = ['root', 'pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head', 'jaw', 'bellows', 'thigh_l', 'calf_l', 'foot_l', 'ball_l', 'clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l', 'index_01_l', 'index_02_l', 'index_03_l', 'middle_01_l', 'middle_02_l', 'middle_03_l', 'ring_01_l', 'ring_02_l', 'ring_03_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l', 'thumb_01_l', 'thumb_02_l', 'thumb_03_l', 'thigh_r', 'calf_r', 'foot_r', 'ball_r', 'clavicle_r', 'upperarm_r', 'lowerarm_r', 'hand_r', 'index_01_r', 'index_02_r', 'index_03_r', 'middle_01_r', 'middle_02_r', 'middle_03_r', 'ring_01_r', 'ring_02_r', 'ring_03_r', 'pinky_01_r', 'pinky_02_r', 'pinky_03_r', 'thumb_01_r', 'thumb_02_r', 'thumb_03_r']
GROUPS = [('Idle','待机',''),('Locomotion','移动',''),('Attack','攻击',''),
          ('Reaction','受击',''),('Special','特殊',''),('Death','死亡',''),('Other','自定义','')]
"""Write the skeleton directly beneath the FBX scene for UE's root motion.

Blender's identity Armature object is a container. Keeping it duplicates the
motion root in importers which do not apply Blender-specific name rules.
"""
from collections import Counter
from struct import pack,unpack

def child(e,id):
    return next(v for v in e.elems if v.id==id)
def dec(e,n):
    e.props[0]=pack('<i',unpack('<i',e.props[0])[0]-n)

def single_root(tree):
    obj=child(tree,b'Objects')
    rel=child(tree,b'Connections')
    defs=child(tree,b'Definitions')
    lookup={e.props[0]:e for e in obj.elems}
    arm=next(e.props[0] for e in obj.elems if e.id==b'Model' and e.props[1][4:].split(b'\x00')[0]==b'Armature')
    real=next(e.props[0] for e in obj.elems if e.id==b'Model' and e.props[1][4:].split(b'\x00')[0]==b'root')
    gone={arm}
    for _ in range(3):
        for conn in rel.elems:
            src,dst=conn.props[1:3]
            if dst in gone and src in lookup and lookup[src].id in {b'NodeAttribute',b'AnimationCurveNode',b'AnimationCurve'}:
                gone.add(src)
    for conn in rel.elems:
        src,dst=conn.props[1:3]
        if dst==arm and src not in gone:
            assert src==real or lookup[src].props[2][4:]==b'Mesh'
            conn.props[2]=pack('<q',0)
    rel.elems[:]=[e for e in rel.elems if not (e.props[1] in gone or e.props[2] in gone)]
    assert any(e.props[1]==real and e.props[2]==pack('<q',0) for e in rel.elems)
    delta=Counter(lookup[i].id for i in gone)
    obj.elems[:]=[e for e in obj.elems if e.props[0] not in gone]
    for e in obj.elems:
        if e.id==b'Pose':
            old=len(e.elems)
            e.elems[:]=[r for r in e.elems if r.id!=b'PoseNode' or child(r,b'Node').props[0] not in gone]
            dec(child(e,b'NbPoseNodes'),old-len(e.elems))
    dec(child(defs,b'Count'),len(gone))
    for group in defs.elems:
        if group.id==b'ObjectType' and group.props[0][4:] in delta:
            dec(child(group,b'Count'),delta[group.props[0][4:]])

def enable():
    from io_scene_fbx import encode_bin
    saved=encode_bin.write
    # An FBX with no mesh has no skin clusters / bind pose. Store the *same*
    # local reference transforms for all animation files as the mesh. Most
    # importers use Lcl T/R/S as the rest skeleton if no cluster is present.
    # The sampled curves, including the first frame, remain unchanged.
    reference={}
    def reference_transforms(tree):
        elems=child(tree,b'Objects').elems
        animated=any(e.id==b'AnimationStack' for e in elems)
        transform={b'Lcl Translation',b'Lcl Rotation',b'Lcl Scaling'}
        for e in elems:
            if e.id!=b'Model' or e.props[2][4:]!=b'LimbNode':continue
            bone=e.props[1]
            props=child(e,b'Properties70')
            if not animated:
                reference[bone]={p.props[0][4:]:p for p in props.elems if p.props[0][4:] in transform}
                continue
            basis=reference[bone]
            for k,prop in enumerate(props.elems):
                name=prop.props[0][4:]
                if name not in transform:continue
                if name in basis:
                    ref=basis[name]
                    assert ref.props_type==prop.props_type
                    prop.props[4:]=ref.props[4:]
                else:
                    assert len(prop.props)==7
                    prop.props[4:]=[pack('<d',1. if name==b'Lcl Scaling' else 0.)]*3
            present={p.props[0][4:] for p in props.elems}
            props.elems.extend(ref for name,ref in basis.items() if name not in present)
    def hooked(filename,root,version):
        single_root(root)
        reference_transforms(root)
        return saved(filename,root,version)
    encode_bin.write=hooked

def choose(objects):
    for item in bpy.context.selected_objects:item.select_set(False)
    for ob in objects:ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]

def write(path,objects,animate):
    choose(objects)
    bpy.context.scene.name=path.stem
    path.parent.mkdir(parents=True,exist_ok=True)
    r=bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,global_scale=1.,
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
        use_space_transform=True,bake_space_transform=False,
        axis_forward='Y',axis_up='Z',object_types={'MESH','ARMATURE'},armature_nodetype='NULL',
        use_mesh_modifiers=False,mesh_smooth_type='FACE',use_tspace=True,
        use_triangles=True,colors_type='NONE',
        use_armature_deform_only=True,add_leaf_bones=False,primary_bone_axis='Y',secondary_bone_axis='X',
        bake_anim=animate,bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.,
        path_mode='STRIP',embed_textures=False,use_custom_props=False)
    if 'FINISHED' not in r:raise RuntimeError(r)




def source(context):
    rig = context.scene.objects.get('Armature')
    if not rig or rig.type != 'ARMATURE' or set(rig.data.bones.keys()) != set(REQUIRED):
        raise RuntimeError('请打开原始 Rasp.blend，并保持原有骨骼名称。')
    if rig.animation_data is None:
        rig.animation_data_create()
    return rig


def activate(context, rig, action, frame=None):
    scene = context.scene
    rig.data.pose_position = 'POSE'
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    if action:
        rig.animation_data.action = action
        start, end = action.frame_range
        scene.frame_start = int(math.floor(start))
        scene.frame_end = int(math.ceil(end))
        scene.use_preview_range = False
    scene.frame_set(int(frame) if frame is not None else scene.frame_start)
    context.view_layer.update()


def output_dir():
    if not bpy.data.filepath:
        raise RuntimeError('请先将工程保存到可写文件夹。')
    base = Path(bpy.data.filepath).parent/'Rasp_Exports'
    base.mkdir(exist_ok=True)
    for i in range(1,10001):
        candidate = base/f'Export_{i:03d}'
        try:
            candidate.mkdir()
            return candidate
        except FileExistsError:
            continue
    raise RuntimeError('请更换导出目录。')


def group_of(name):
    return CATALOG.get(name,(None,'Other'))[1]


def export_assets(context, mode):
    scene = context.scene
    layer = context.view_layer
    rig = source(context)
    if context.mode != 'OBJECT':
        raise RuntimeError('请先切换到物体模式。')
    if abs(scene.unit_settings.scale_length-.01) > 1e-6 or abs(scene.render.fps/scene.render.fps_base-30)>1e-6:
        raise RuntimeError('导出设置需要单位倍率 0.01 与 30 fps。')
    if any(abs(v-u)>1e-6 for a,b in zip(rig.matrix_world,Matrix.Identity(4)) for v,u in zip(a,b)):
        raise RuntimeError('请保持 Armature 对象位于原点，旋转归零，缩放为 1。')
    if not rig.visible_get(view_layer=layer):
        raise RuntimeError('请先打开当前视图层中的 Armature 显示。')
    if any(not t.mute and len(t.strips)>0 for t in rig.animation_data.nla_tracks):
        raise RuntimeError('请先静音或移开 NLA 轨道，再单独烘焙动作。')
    mesh = scene.objects.get('SK_Rasp')
    selected = list(context.selected_objects)
    active = layer.objects.active
    old = rig.animation_data.action
    if mode=='ACTIVE':
        if not old:
            raise RuntimeError('请先选择一个动作。')
        chosen = [old]
    elif mode=='ALL':
        chosen = [a for a in bpy.data.actions if a.name.startswith('AS_Rasp_')]
    elif mode=='MESH':
        if not mesh or mesh.type!='MESH' or not mesh.visible_get(view_layer=layer):
            raise RuntimeError('需要原始可见网格 SK_Rasp。')
        chosen = []
    else:
        raise RuntimeError(mode)
    for action in chosen:
        if not re.fullmatch(r'[A-Za-z0-9_]+', action.name):
            raise RuntimeError('请用英文、数字或下划线命名动作，与 UE 对齐。当前为 '+action.name)
        if action.frame_range[1] <= action.frame_range[0]:
            raise RuntimeError('动作至少需要两个采样时刻。')
    if len({a.name.lower() for a in chosen})!=len(chosen):
        raise RuntimeError('动作重名，请先改名。')
    original=(scene.name,scene.frame_start,scene.frame_end,scene.frame_current,
              scene.frame_subframe,scene.use_preview_range,scene.frame_preview_start,
              scene.frame_preview_end,rig.data.pose_position)
    matrices={p.name:p.matrix_basis.copy() for p in rig.pose.bones}
    from io_scene_fbx import encode_bin
    previous_writer=encode_bin.write
    output=output_dir()
    try:
        enable()
        activate(context,rig,None)
        if mode=='MESH':
            # Blender 5.x ignores Material.use_nodes=False. Disconnect images
            # while writing the mesh so UE will not link the OpenGL normal map.
            images=[(n,n.image) for m in mesh.data.materials if m and m.node_tree
                    for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]
            try:
                for n,_ in images:n.image=None
                write(output/'Mesh'/'SK_Rasp.fbx',[rig,mesh],False)
            finally:
                for n,image in images:n.image=image
        else:
            with tempfile.TemporaryDirectory(prefix='RaspBind_') as stage:
                write(Path(stage)/'Bind.fbx',[rig],False)
                for action in chosen:
                    activate(context,rig,action)
                    path=output/'Animations'/group_of(action.name)/(action.name+'.fbx')
                    write(path,[rig],True)
    finally:
        encode_bin.write=previous_writer
        (name,first,last,current,subframe,preview,pa,pb,pose)=original
        activate(context,rig,old,current)
        scene.name=name
        scene.frame_start=first
        scene.frame_end=last
        if preview:
            scene.use_preview_range=True
            scene.frame_preview_start=pa
            scene.frame_preview_end=pb
        else:
            scene.use_preview_range=False
        for p in rig.pose.bones:p.matrix_basis=matrices[p.name]
        rig.data.pose_position=pose
        scene.frame_set(current,subframe=subframe)
        bpy.ops.object.select_all(action='DESELECT')
        for item in selected:item.select_set(True)
        layer.objects.active=active
        layer.update()
    return output


class RASP_OT_pick(bpy.types.Operator):
    bl_idname='rasp.pick'
    bl_label='切换溺声动作'
    bl_description='将动作赋给 Armature 并按动作长度设置时间轴'
    bl_options={'REGISTER','UNDO'}
    clip: StringProperty()
    def execute(self, context):
        try:
            rig=source(context)
            action=bpy.data.actions.get(self.clip)
            if action is None:raise RuntimeError('未找到 '+self.clip)
            activate(context,rig,action)
        except Exception as e:
            self.report({'ERROR'},str(e))
            return {'CANCELLED'}
        return {'FINISHED'}


class RASP_OT_rest(bpy.types.Operator):
    bl_idname='rasp.rest'
    bl_label='查看绑定姿势'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        rig=source(context)
        rig.data.pose_position='REST' if rig.data.pose_position=='POSE' else 'POSE'
        return {'FINISHED'}


class RASP_OT_jump(bpy.types.Operator):
    bl_idname='rasp.jump'
    bl_label='跳到动作标记'
    direction: bpy.props.IntProperty(default=1)
    def execute(self,context):
        rig=source(context)
        a=rig.animation_data.action
        if a is None:return {'CANCELLED'}
        keys=sorted(set(m.frame for m in a.pose_markers))
        if not keys:
            self.report({'INFO'},'此动作没有标记。')
            return {'CANCELLED'}
        scene=context.scene
        point=scene.frame_current
        frame=(next((t for t in keys if t>point),keys[0]) if self.direction>0
               else next((t for t in keys[::-1] if t<point),keys[-1]))
        scene.frame_set(frame)
        names=' / '.join(m.name for m in a.pose_markers if m.frame==frame)
        self.report({'INFO'},f'F{frame}  {names}')
        return {'FINISHED'}


class RASP_OT_export(bpy.types.Operator):
    bl_idname='rasp.export'
    bl_label='导出溺声 FBX'
    bl_description='在工程旁新建 Rasp_Exports 批次目录。保留现有文件，恢复导出前的动作和时间轴'
    mode: EnumProperty(items=[('ACTIVE','当前动作',''),('ALL','全部 AS_Rasp_ 动作',''),
                              ('MESH','LOD0 骨骼网格','')])
    def execute(self,context):
        try:
            output=export_assets(context,self.mode)
        except Exception as e:
            self.report({'ERROR'},str(e))
            return {'CANCELLED'}
        self.report({'INFO'},'已导出到 '+str(output))
        return {'FINISHED'}


class RASP_PT_panel(bpy.types.Panel):
    bl_idname='RASP_PT_panel'
    bl_label='溺声  /  动画与 FBX'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='RASP'
    def draw(self,context):
        panel=self.layout
        try:
            r=source(context)
        except RuntimeError:
            panel.label(text='请先打开 Rasp.blend',icon='INFO')
            return
        wm=context.window_manager
        a=r.animation_data.action
        if a:
            panel.label(text=a.name,icon='ACTION')
            keys=[m.name for m in a.pose_markers if m.frame==context.scene.frame_current]
            if keys:panel.label(text=' / '.join(keys),icon='MARKER_HLT')
        row=panel.row(align=True)
        row.operator('rasp.rest',text='恢复动作' if r.data.pose_position=='REST' else '绑定姿势',icon='ARMATURE_DATA')
        row.operator('screen.animation_play',text='播放 / 停止',icon='PLAY')
        row=panel.row(align=True)
        row.operator('rasp.jump',text='上一标记',icon='PREV_KEYFRAME').direction=-1
        row.operator('rasp.jump',text='下一标记',icon='NEXT_KEYFRAME').direction=1
        panel.separator()
        row=panel.row(align=True)
        row.prop(wm,'rasp_group',text='')
        row.prop(wm,'rasp_root',text='根运动')
        box=panel.column(align=True)
        for b in bpy.data.actions:
            if not b.name.startswith('AS_Rasp_') or group_of(b.name)!=wm.rasp_group: continue
            root=b.name.endswith('_RM')
            if root and not wm.rasp_root:continue
            if not root and wm.rasp_root and bpy.data.actions.get(b.name+'_RM'):continue
            text=CATALOG.get(b.name,(b.name[8:],'Other'))[0].replace('（根运动）','  RM')
            op=box.operator('rasp.pick',text=text,icon='RADIOBUT_ON' if a==b else 'RADIOBUT_OFF',depress=a==b)
            op.clip=b.name
        panel.separator()
        panel.label(text='UE5 · 厘米制 FBX')
        row=panel.row(align=True)
        row.enabled=context.mode=='OBJECT'
        row.operator('rasp.export',text='当前动作').mode='ACTIVE'
        row.operator('rasp.export',text='全部动作').mode='ALL'
        row=panel.row()
        row.enabled=context.mode=='OBJECT'
        row.operator('rasp.export',text='主网格与骨架',icon='EXPORT').mode='MESH'


classes=[RASP_OT_pick,RASP_OT_rest,RASP_OT_jump,RASP_OT_export,RASP_PT_panel]

def unregister():
    for cls in reversed(classes):
        old=getattr(bpy.types,cls.bl_idname if isinstance(cls,type) and issubclass(cls,bpy.types.Panel) else cls.__name__,None)
        if old is not None:bpy.utils.unregister_class(old)
    for k in ['rasp_group','rasp_root']:
        if hasattr(bpy.types.WindowManager,k):delattr(bpy.types.WindowManager,k)

def register():
    unregister()
    for cls in classes:bpy.utils.register_class(cls)
    bpy.types.WindowManager.rasp_group=EnumProperty(items=GROUPS,default='Idle')
    bpy.types.WindowManager.rasp_root=BoolProperty(default=False)

if __name__=='__main__':
    register()
