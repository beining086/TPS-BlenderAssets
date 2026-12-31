# 溺声 · UE 5.5 编辑器批量导入

`Tools/Import_Rasp.py` 会新建一套骨骼网格体、骨架、动画、纹理和基础材质。只需导入一部分资源时，更适合按主说明手动操作。

**验证范围**　已按 UE 5.5 的 Python API 文档核对接口，用本包文件和模拟编辑器测试导入步骤与故障处理。尚未在 Unreal Editor 中实机运行。推荐先用空白项目试导，检查朝向、材质与根运动。Epic 将这一版 Python API 标为实验性功能。

## 运行

1. 完整解压 `Rasp_UE5`。让 `Tools`、`Mesh`、`Textures` 和 `Animations` 保持同级。脚本从自身所在位置查找资源，不用改代码或安装系统 Python。
2. 在 UE 5.5 的 **Edit → Plugins** 中启用 **Python Editor Script Plugin**。建议同时启用 **Editor Scripting Utilities**。重启编辑器，等内容浏览器完成资源扫描，退出播放或模拟模式。
3. 从 **File → Execute Python Script** 选择解压后的 `Tools/Import_Rasp.py`。也可以在 **Output Log** 底部的 **Cmd** 输入以下命令，将引号内的路径换成实际文件路径。两种方式选一种。

   ```text
   py "D:/Assets/Rasp_UE5/Tools/Import_Rasp.py"
   ```

4. 在 **Output Log** 搜索 `[Rasp]`。完整通过时，末行应显示 `动画通过 54/54 | 可选项警告 0`。“新建目录”一行给出本次目录，默认 `/Game/Rasp` 对应内容浏览器的 `Content/Rasp`。

每次运行分配独立目录。遇到同名文件夹、同名资产或已注册内容会顺延至 `Rasp_02`、`Rasp_03` 等。脚本只保存本次生成的资源，不删除旧文件，也不执行 Save All。取消会在当前任务结束后生效。中断后已保存的内容保留，未通过核验的对象可能仍在编辑器内处于未保存状态。重跑会另外创建一套资源。

## 导入结果与检查方法

| 位置 | 预期结果 | 实机检查 |
| --- | --- | --- |
| `Mesh` | `SK_Rasp` 和一个新骨架。主网格读入法线与切线，LOD1、LOD2 依次附加在同一网格上。 | 切换 LOD0、1、2，比较肩颈、指爪和嘴部。应朝 +X、+Z 向上。 |
| `Animations` | 六类共 54 条 Anim Sequence，30 fps，复用同一骨架。15 条 `_RM` 启用根运动，19 条循环片段勾选 Loop。 | `AS_Rasp_Idle` 应为 4.8 秒，含首尾 145 个采样。对照 `AS_Rasp_Walk` 和 `AS_Rasp_Walk_RM`，在动画预览中观察根轨迹并切换根运动处理。死亡动作关闭循环。 |
| `Textures` | 导入四张 PNG，仅 BaseColor 开 sRGB。Normal_DX 使用 Normalmap 压缩，Flip Green Channel 关闭。ORM 和 Tissue 使用 Masks。 | 用侧光看肌理起伏。若凹凸方向反了，先检查法线纹理和绿色通道。 |
| `Materials` | 骨骼网格体材质 `M_Rasp` 绑定至唯一材质槽。BaseColor 接 Base Color，Normal_DX 接 Normal。ORM 的 R、G、B 依次接 Ambient Occlusion、Roughness、Metallic。Tissue 只导入，保留作后续调整。 | 等待着色器编译完成。若出现默认棋盘格，检查材质编译日志、材质槽和纹理采样类型。 |

脚本核对动画骨架、采样数、时长、根运动开关及循环标志。动画蓝图或状态机可以覆盖播放行为。在游戏中驱动角色位移，还要为动画蓝图选择适合项目的 Root Motion Mode。脚本不创建物理资产、碰撞体、动画通知、动画蓝图或战斗逻辑。

## 有警告或错误时

- **传统 FBX 选项未生效。** 脚本为主网格和动画显式指定 `FbxFactory` 与 `FbxImportUI`，并检查返回的导入类型和参数。只出现“检测到 Interchange”时可继续。若实际返回的类型、方向或比例异常，脚本会停止。先在 **Output Log → Cmd** 输入 `Interchange.FeatureFlags.Import.FBX` 查看原值。若为 1，可在此会话中输入 `Interchange.FeatureFlags.Import.FBX 0`，再运行脚本。完成后输入 `Interchange.FeatureFlags.Import.FBX 1` 恢复原值。脚本自身不写控制台变量或配置文件。
- **手动补入 FBX。** 主网格、LOD 与动画统一关闭 **Convert Scene**、**Convert Scene Unit**、**Force Front XAxis**，保持 **Import Uniform Scale = 1**，导入位移和旋转均为零。网格选择 **Import Normals and Tangents**。动画选择刚生成的骨架，关闭 **Import Mesh**，开启 **Import Animations**，使用 **Exported Time** 与 30 fps。
- **某级 LOD 警告。** 先在骨骼网格体编辑器检查实际层数。UE 的 `import_lod` 只接收主网格、层级与文件路径，无法逐级传入整套 FBX 参数。脚本检查返回值、层数和重算法线及切线的开关。若缺失，从 `Mesh/LODs` 按顺序导入缺少的层级。若已经有该级，先检查 Build Settings 中的 Recompute Normals 和 Recompute Tangents 是否关闭。
- **纹理或材质警告。** 先按上表检查纹理压缩和 sRGB，再手工补连缺失的输入并指定材质槽。脚本会继续导入动画。
- **动画数量不足。** 查找日志列出的具体文件。核对解压目录、骨架和 30 fps 设置。脚本在创建目录前检查主网格和全部动画的文件头。导入期间单条动画校验失败会记录文件名并继续其他动画。若出现目标重名、资源越界或保存失败，先查本次目录和内容目录写入权限。

## Epic 官方资料

[UE 5.5 编辑器 Python 脚本](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python?application_version=5.5) · [Interchange 与 FBX 开关](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine?application_version=5.5) · [AssetImportTask](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/AssetImportTask?application_version=5.5) · [FbxImportUI](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/FbxImportUI?application_version=5.5) · [SkeletalMeshEditorSubsystem](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/SkeletalMeshEditorSubsystem?application_version=5.5) · [MaterialEditingLibrary](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialEditingLibrary?application_version=5.5)
