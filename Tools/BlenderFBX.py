"""Export selected static meshes as individual FBX files at their local pivots.
Local axes are preserved and world scale is baked. Does not change the source.
"""
import bpy, re
from pathlib import Path
from mathutils import Matrix


def export_selected(context, directory):
    if context.mode != 'OBJECT' or abs(context.scene.unit_settings.scale_length-1)>1e-6:
        raise ValueError("请使用对象模式，Unit Scale 设为 1.0")
    chosen = list(context.selected_objects)
    active = context.view_layer.objects.active
    if not chosen or any(o.type != 'MESH' for o in chosen):
        raise ValueError("只选择需要导出的静态网格")
    plan = {}
    for obj in chosen:
        stem = re.sub('[^a-zA-Z0-9_]+','_',obj.name).strip('_')
        if not stem:
            raise ValueError("请为模型添加英文名称 " + obj.name)
        stem = stem if stem.startswith('SM_') else 'SM_'+stem
        dest = Path(directory)/(stem+'.fbx')
        if dest.exists() or dest in plan:
            raise ValueError("文件重名，请换一个空目录或修改模型名 " + str(dest))
        t,q,s = obj.matrix_world.decompose()
        basis = Matrix.LocRotScale(t,q,s)
        if min(s)<=0 or max(abs(basis[i][j]-obj.matrix_world[i][j]) for i in range(3) for j in range(3)) > 1e-5:
            raise ValueError("请先处理镜像、零缩放或剪切变换 " + obj.name)
        plan[dest] = (obj,s)
    deps = context.evaluated_depsgraph_get()
    bpy.ops.object.select_all(action='DESELECT')
    try:
        for dest,(obj,scale) in plan.items():
            clone = bpy.data.meshes.new_from_object(obj.evaluated_get(deps),preserve_all_data_layers=True,depsgraph=deps)
            tmp = bpy.data.objects.new(dest.stem+'_Export',clone)
            try:
                clone.transform(Matrix.Diagonal((*scale,1)))
                context.scene.collection.objects.link(tmp)
                for i,slot in enumerate(obj.material_slots):
                    if i<len(clone.materials) and slot.material:
                        clone.materials[i]=slot.material
                tmp.select_set(True)
                context.view_layer.objects.active=tmp
                context.view_layer.update()
                result=bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,
                    object_types={'MESH'},use_triangles=True,bake_anim=False,
                    apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
                    axis_forward='-Y',axis_up='Z',use_custom_props=False,
                    mesh_smooth_type='FACE',path_mode='STRIP',embed_textures=False)
                if 'FINISHED' not in result:
                    raise RuntimeError("FBX 导出失败 "+str(dest))
            finally:
                bpy.data.objects.remove(tmp,do_unlink=True)
                if not clone.users:bpy.data.meshes.remove(clone)
    finally:
        for obj in chosen:obj.select_set(True)
        context.view_layer.objects.active=active
    return len(plan)


class TPS_OT_SendFBX(bpy.types.Operator):
    bl_idname='tps.send_fbx'
    bl_label='导出 TPS 静态模型'
    directory: bpy.props.StringProperty(subtype='DIR_PATH')
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            count=export_selected(context,self.directory)
        except Exception as e:
            self.report({'ERROR'},str(e))
            return {'CANCELLED'}
        self.report({'INFO'},f'已导出 {count} 个 FBX')
        return {'FINISHED'}


if __name__=='__main__':
    old=getattr(bpy.types,'TPS_OT_SendFBX',None)
    if old:bpy.utils.unregister_class(old)
    bpy.utils.register_class(TPS_OT_SendFBX)
    bpy.ops.tps.send_fbx('INVOKE_DEFAULT')
