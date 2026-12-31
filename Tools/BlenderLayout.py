"""Run in Blender's Scripting workspace. Select unmodified TPS objects first."""
import bpy
from bpy_extras.io_utils import ExportHelper
from mathutils import Matrix
from pathlib import Path
import json

def signature(mesh):
    from hashlib import sha256
    from array import array
    h = sha256()
    for data, prop, kind, n in [(mesh.vertices,'co','f',3), (mesh.loops,'vertex_index','i',1),
                                (mesh.polygons,'material_index','i',1)] + [(layer.data,'uv','f',2) for layer in mesh.uv_layers]:
        buf = array(kind,[0]) * (n * len(data))
        data.foreach_get(prop,buf)
        h.update(buf.tobytes())
    return h.hexdigest()


def layout(scene, objects):
    if abs(scene.unit_settings.scale_length - 1) > 1e-6:
        raise ValueError("请先设置 Unit Scale = 1.0")
    rows = []
    mirror = Matrix.Diagonal((1,-1,1,1))
    errors = []
    for obj in objects:
        if (obj.type != 'MESH' or not obj.get('ue_asset') or obj.modifiers or
                obj.data.shape_keys or signature(obj.data) != obj.get('tps_geometry')):
            errors.append(obj.name)
            continue
        world = mirror @ obj.matrix_world @ mirror
        t,q,s = world.decompose()
        basis = Matrix.LocRotScale(t,q,s)
        if min(s) <= 0 or max(abs(basis[i][j]-world[i][j]) for i in range(3) for j in range(3)) > 1e-5:
            raise ValueError("请移除镜像、零缩放或剪切变换 " + obj.name)
        rows.append(dict(asset=obj['ue_asset'], name=obj.name, cm=list(t*100),
                         xyzw=[q.x,q.y,q.z,q.w], scale=list(s)))
    if errors:
        raise ValueError("请分开用 FBX 导出无 UE 引用或已修改的对象 " + ', '.join(errors[:8]))
    if not rows:
        raise ValueError("请先在对象模式选中要摆放的资产")
    return dict(format='TPS-layout-v1', instances=rows)


class TPS_OT_SendLayout(bpy.types.Operator, ExportHelper):
    bl_idname = "tps.send_layout"
    bl_label = "导出 TPS 场景摆放"
    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={'HIDDEN'})

    def execute(self, context):
        try:
            context.view_layer.update()
            data = layout(context.scene, context.selected_objects)
            Path(self.filepath).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
        except (ValueError,OSError) as e:
            self.report({'ERROR'},str(e))
            return {'CANCELLED'}
        self.report({'INFO'},f"已导出 {len(data['instances'])} 个模型的位置，使用 UE 原材质")
        return {'FINISHED'}


if __name__ == '__main__':
    old = getattr(bpy.types,'TPS_OT_SendLayout',None)
    if old:
        bpy.utils.unregister_class(old)
    bpy.utils.register_class(TPS_OT_SendLayout)
    bpy.ops.tps.send_layout('INVOKE_DEFAULT')
