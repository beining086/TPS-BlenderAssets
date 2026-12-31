# 盐壳 Saltbound V2 · Unreal Engine 5 导入与验收

可与首版共存。若已导入首版，在新的 `/Game/SaltboundV2` 目录里操作，保留原工程中的资源与引用。

先解压整个包，保留 `Mesh`、`Textures`、`Animations` 和 `Docs` 的相对位置。**首次导入请新建专用 Skeleton，全部动作都选用它。** 角色有独立下颌、右手三根分节长爪和左手指骨，直接指定 UE 的 Manny 或 Quinn 会丢失专用骨骼。

文件使用厘米、Z 向上、30 fps，一条动画一个 FBX。动作均为原地动画，由角色移动组件控制行进和转向。文件包提供 FBX 和 PNG 源资产。蓝图、碰撞体调校、攻击伤害、声音与动画通知需要在项目里设置。

## 已有首版 · 只升级动画

首版原始网格与新版共用 40 根骨骼、父子层级及绑定姿势。可以保留首版的网格、材质、物理资产和蓝图，仅导入 V2 的独立动画。以下流程适用于未经改骨、改名或重绑的首版。

1. 在内容浏览器打开原来的 `SK_Saltbound`，记下它关联的 **Skeleton** 资源路径和导入时的坐标转换、旋转及缩放。新建空目录 `/Game/SaltboundV2/Animations`，避免与首版同名动作混用。
2. 只选新版 `Animations/AS_Saltbound_Walk.fbx`。导入类型选择 Animation，**Skeleton** 指向第一步记录的首版骨架。关闭 **Import Mesh** 和 **Update Skeleton Reference Pose**，开启 **Import Animations** 与 **Import Bone Tracks**。使用 **Exported Time**、30 fps，导入变换与首版保持一致。
3. 在新版 Walk 的动画编辑器中将预览网格设为首版 `SK_Saltbound`，检查脚底、下颌和右爪。通过后，在同一新目录中批量导入其余新版动画，继续使用首版 Skeleton。若引擎提示合并骨骼失败、重建 Skeleton 或修改参考姿势，请取消并检查骨架路径和导入器设置。
4. 在现有 Animation Blueprint、Blend Space 或 Montage 中逐项替换想升级的 Sequence 引用。首版其他动作可继续使用。新版时间轴和步频已有变化，请按下方速度表与命中窗口重新布置脚步、伤害通知和同步标记。先测试新引用，再保存蓝图。

下方完整导入脚本会创建独立 Skeleton。只升级动画时，可使用以上手动流程，或参阅[批量升级指引](Upgrade_zh.md)。

## 全新导入方式一 · 手动导入

推荐先用网格和 `AS_Saltbound_Idle.fbx` 检查朝向与尺寸，再批量导入其余动作。

1. 在内容浏览器中建立 `SaltboundV2/Mesh`，导入 `Mesh/SK_Saltbound.fbx`。启用 **Skeletal Mesh** 和 **Import Mesh**。**Skeleton** 保留 None，让 UE 创建新骨架。关闭 **Import Animations**、**Import Materials** 和 **Import Textures**。**Create Physics Asset** 可开启，后续需手动检查。
2. 在高级选项中，选 **Import Normals**，切线由引擎生成。关闭 **Use T0 As Ref Pose** 和 **Update Skeleton Reference Pose**。保持缩放 1、位移和旋转为 0，打开 **Convert Scene** 和 **Convert Scene Unit**，关闭 **Force Front XAxis**。网格与动作都沿用这套变换。
3. 导入三张 PNG，按下表设置，在 `M_Saltbound` 中添加三个 Texture Sample。使用 **Opaque / Default Lit**，启用 **Used with Skeletal Mesh**，将材质分配到骨骼网格的第一个材质槽并保存。
4. 在 `SaltboundV2/Animations` 导入动作。选择步骤 1 生成的 Skeleton，关闭 **Import Mesh**，开启 **Import Animations** 和 **Import Bone Tracks**。选择 **Exported Time**，勾选 **Use Default Sample Rate**（30 fps）。第一条预览正确后，可对其余动画使用 **Import All**。

| 纹理名后缀 | sRGB | Compression Settings | 材质连线 |
| --- | --- | --- | --- |
| `_BaseColor` | 开 | Default | RGB → Base Color |
| `_Normal` | 关 | Normalmap | RGB → Normal，已按 DirectX 方向生成，关闭 Flip Green Channel |
| `_ORM` | 关 | Masks | R → Ambient Occlusion，G → Roughness，B → Metallic |

**导入面板和上述选项不同**时，可能使用了新版 Interchange。优先按同名功能配置，在动画页指定已有的 Skeleton。如编辑器仍支持传统 FBX 导入器，可先在 Output Log 的 **Cmd** 模式输入 `Interchange.FeatureFlags.Import.FBX` 查看原值。原值为 1 时，执行 `Interchange.FeatureFlags.Import.FBX 0`，重新打开导入对话框。完成后执行 `Interchange.FeatureFlags.Import.FBX 1` 恢复。若命令不存在，请按当前版本的导入面板操作。

## 全新导入方式二 · 可选的编辑器 Python 导入脚本

脚本面向 UE 5.5 的传统 FBX 工厂。工作环境没有安装 Unreal Editor，尚未在引擎内执行。引擎版本、启用的插件及项目设置可能影响自动导入，手动流程可独立使用。

1. 在 **Edit → Plugins** 启用 **Python Editor Script Plugin** 和 **Editor Scripting Utilities**，重启编辑器。
2. 打开关卡，确认 `/Game/SaltboundV2` 为空或尚未创建。若需要其他目录，修改 `Import_Saltbound.py` 顶部的 `DEST`。不要同时进行其他 FBX 导入。
3. 在 **File → Execute Python Script** 选择解压目录里的 `Import_Saltbound.py`。脚本会检查文件清单，导入网格、贴图和动作，创建并应用材质，检查骨架及动作时长，最后保存目标目录。遇到支持该开关的 UE 5.5 及以上版本时，会临时切换 FBX 导入器，在结束时恢复开关值。
4. 在 **Output Log** 搜索 `Saltbound |` 查看导入数量。若中途出错，已创建的内容可能仍在项目里。请先检查日志和已生成的资源，再换用空目录或按手动流程补齐缺项。脚本会拒绝覆盖目标目录中已有的资源。

## 可选 · 接入两级远景网格

两个简化网格共用主网格的骨架、材质和动画，单独提供在 `Optional_LODs`。上述 Python 脚本只创建主网格。如需在远处减少面数，请在主网格中逐级追加。

1. 双击 `SK_Saltbound`，在 Skeletal Mesh Editor 的 **Asset Details / Mesh Details → LOD Settings → LOD Import** 下拉菜单中选择导入 LOD 1，再选择 `SK_Saltbound_LOD1.fbx`。
2. 以同样方式导入 LOD 2，选择 `SK_Saltbound_LOD2.fbx`。两级都沿用原始单位与朝向。检查材质映射指向主网格的第 0 槽。
3. 依次强制显示 LOD 0、1、2，播放 Walk 和 Swipe，观察肩部、爪尖和脚底后保存。恢复 Auto，在常用镜头距离下调整 **Screen Size**，以轮廓变化和目标平台性能确定切换距离。近景对话、攻击特写优先使用 LOD 0。

## 放进关卡

首次验收可按下面三条路径播放，动作名省略共同前缀 `AS_Saltbound_`。

| 验收项 | 播放顺序 | 观察重点 |
| --- | --- | --- |
| 巡逻与追击 | Idle → Search → Alert → Walk → Run | 注意左右脚交替落地、重臂的惯性以及步长变化。平地测试时让角色按下方速度表移动 |
| 近战 | Idle → Swipe → Idle → Slam → Idle → Bite | 横扫看肩部带动钩爪，重砸看爪尖接地，扑咬看嘴部与目标的相对位置 |
| 倒地 | Walk → DeathFront → 保持末帧 | 在进入死亡状态时停止移动。查看膝、左掌、胸和头部的接地顺序 |

### 移动播放设置

表中数值按 Play Rate 1.0 计算。先在平地测试单条动作，再接入混合空间。若要改变直线移动速度，可用实际速度除以表中目标速度来调节 Play Rate。转身时按角速度驱动 Actor，关闭额外的自动朝向更新。

| 动作 | 一个循环 | 角色移动 | 角色偏航 |
| --- | --- | --- | --- |
| `Walk` · 失衡逼近 | 2.733 秒 | 92 cm/s | 保持 |
| `Limp` · 滞足拖行 | 3.600 秒 | 49 cm/s | 保持 |
| `Run` · 抢步追击 | 1.367 秒 | 284 cm/s | 保持 |
| `Backpedal` · 探步后撤 | 2.600 秒 | 69 cm/s | 保持 |
| `StrafeL` · 左移包抄 | 2.400 秒 | 44 cm/s | 保持 |
| `StrafeR` · 压肩右移 | 2.433 秒 | 43 cm/s | 保持 |
| `TurnL` · 循声左转 | 1.333 秒 | 0 cm/s | -90°，约 -67.5°/s |
| `TurnR` · 探肩右转 | 1.200 秒 | 0 cm/s | +90°，约 +75.0°/s |

从本角色视角判断左右。后撤使用朝后的移动向量，横移分别使用朝左、朝右的向量。原地转身时保持位置不变。

### 关卡测试

- **对齐角色。** 在 Skeletal Mesh Editor 中确认参考姿势约 2 米高、靴底接近地平线、根骨为 `root`。把网格放进 Character 时，Mesh 的相对 Z 通常为负的胶囊半高。查看角色箭头与脸的方向，若脸朝 Actor 的 +Y，将 Mesh 相对 Yaw 调为 −90°。若朝 −Y，调为 +90°。先在平地测试。
- **移动。** 在 Animation Blueprint 的移动状态放入 Idle、Walk 和 Run，横移和后撤按本地速度方向选择。按 [Animations.json](Animations.json) 的 `speed_cm_s` 匹配播放速度。循环动作保留重复的末帧以便插值，时长为 `(frames − 1) / 30` 秒。关闭 Root Motion。转身片段按 `yaw_deg` 在片段时长内旋转 Actor，避免再叠加控制器的自动转身。
- **攻击。** 在 Skeleton 中给 `talon_1_r`、`talon_2_r`、`talon_3_r` 末端分别放置 Socket，按实际爪尖位置微调。在攻击 Montage 里依照 `hits` 添加 Notify State。有效期内在各个 Socket 上一帧与当前帧之间做球形扫掠，同一段命中窗口对同一目标去重。撕咬动作使用 `jaw` 对准口部，避免把提前伸出的手臂算作撕咬命中。元数据帧号从 1 开始，帧 n 在 UE 时间轴对应 `(n − 1) / 30` 秒。脚步 `steps` 使用同一时间基准。
- **倒地。** 关闭死亡动画的循环，并在动画状态机中保持最后姿势。先停止角色移动并取消未完成的攻击通知。若要切换布娃娃，先在 Physics Asset Editor 检查手指、长爪和肩部的小碰撞体，排除相邻刚体自碰撞后再启用物理模拟。
- **排查异常。** 模型和动画比例相差 100 倍、动作横躺或骨架报错时，先确认两次导入的单位、旋转、转换选项和 Skeleton 一致。再单独导入一份 Idle 排查。若循环时滑步，先检查 Actor 的实际速度及 Play Rate。颜色发灰或反光异常时，优先检查 ORM 的 sRGB 和各通道顺序。

## 随包验证记录

[Readback.json](Readback.json) 记录 Blender 4.3.2 的回读结果。每个顶点最多受 4 根骨骼影响。UE 工程中的材质显示、碰撞、蓝图和运行时过渡仍需在目标项目里检查。

## 查阅 Epic 官方文档

- [FBX Import Options Reference · UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.5)
- [Importing Animations Using FBX · UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-animations-using-fbx-in-unreal-engine?application_version=5.5)
- [Importing Skeletal Mesh LODs Using FBX · UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-skeletal-mesh-lods-using-fbx-in-unreal-engine?application_version=5.5)
- [Importing Assets Using Interchange · UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine?application_version=5.6)
- [Scripting the Unreal Editor Using Python · UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python?application_version=5.5)
- [FbxImportUI](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/FbxImportUI?application_version=5.5) 与 [MaterialEditingLibrary](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialEditingLibrary?application_version=5.5)
