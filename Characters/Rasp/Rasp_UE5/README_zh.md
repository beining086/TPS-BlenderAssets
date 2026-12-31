# 溺声　RASP

一个为狭窄通道设计的写实变异追猎者。站立时它能用长臂封路，双手撑地后能钻入低通道。主要动作线索来自颈背呼吸囊、下颌和肩带。两臂等长，掌和五指镜像。躯干直接由连续的生物皮膜覆盖，全身无服装、护甲或骨质外壳。

**首次导入请从 [SK_Rasp.fbx](Mesh/SK_Rasp.fbx) 开始。** 这是厘米制 FBX 源资产包。导入后由 UE5 生成本项目的骨骼网格、骨架与动画资源。只做预览可以先导入主网格、三张基础贴图和一个 [待机动作](Animations/Idle/AS_Rasp_Idle.fbx)。使用 UE 5.5 且要全量导入时，可以按[脚本说明](Tools/Automation_zh.md)运行 [Import_Rasp.py](Tools/Import_Rasp.py)。两条路径任选其一。

## 01　网格与骨架

1. 先完整解压。打开 Content Browser，在空文件夹导入单个 `Mesh/SK_Rasp.fbx`。选择 **Skeletal Mesh**，开启 **Import Mesh**，**Skeleton** 留空以创建新骨架。关闭 **Import Animations**、**Import Materials** 和 **Import Textures**。物理资产按项目需要创建。
2. 传统 FBX 导入器中，设 **Import Uniform Scale = 1**，位移和旋转均为零。关闭 **Convert Scene**、**Convert Scene Unit**、**Force Front XAxis**，所有网格及动画保持相同设置。文件已按 +X 前、+Z 上、厘米制摆放。法线选 **Import Normals and Tangents**。关闭 **Use T0 As Ref Pose** 和 **Update Skeleton Reference Pose**。
3. 打开骨骼网格体，查看绑定姿势和骨骼树。预期身高约 **213 cm**，唯一顶层骨骼是 `root`，其下为 `pelvis`。网格只有一个材质槽。若模型旋转 90° 或相差百倍大小，先核对导入选项，再导动画。
4. 要使用远近切换，从 Skeletal Mesh Editor 的 LOD 导入功能依次载入 [LOD1](Mesh/LODs/SK_Rasp_LOD1.fbx) 和 [LOD2](Mesh/LODs/SK_Rasp_LOD2.fbx)，将其附加到已有网格。手动切换三个层级，检查轮廓和材质槽。若特写时细小 UV 岛出现接缝，可比较 Build Settings 中 **Use Full Precision UVs** 开关的结果。

| 层级 | 三角面 | FBX 控制点 | 每侧外臂镜像点 | 推荐观看距离 |
| --- | ---: | ---: | ---: | --- |
| LOD0 | 115,308 | 57,678 | 7,658 | 近景、过场、首领战 |
| LOD1 | 52,000 | 26,024 | 3,775 | 普通交战 |
| LOD2 | 23,600 | 11,824 | 1,780 | 远景、群体 |

三档都使用同一套 UV 图集、材质和自定义的 55 骨骨架，每顶点最多四个骨骼影响。UE 可因接缝和切线拆点，渲染顶点数可能增加。双臂从肩经肘到腕均为 86.67 cm。表中镜像点按离身体中线超过 29 cm 的范围计数。动作中左右手会分别承重、抓握和出击。

这副骨架有独立的 `jaw`、背囊骨 `bellows` 和每指三节的手骨。导入同包动画直接选本次创建的 Skeleton。若要使用 Manny 的其他动画，需另建 IK Rig 与 IK Retargeter 并校准肢长和伏姿。

> UE 小版本会影响 FBX 面板。若 Interchange 隐藏了传统选项，先在 Output Log 的 Cmd 查询 `Interchange.FeatureFlags.Import.FBX`。在保留传统导入器且支持该开关的版本中，原值为 1 时可临时输入 `Interchange.FeatureFlags.Import.FBX 0`，完成本批资源后再恢复为 1。也可继续使用 Interchange，确保动画只选本包骨架，统一比例和朝向，并先做下方的短距离测试。

## 02　4K 材质

在 Content Browser 导入 `Textures` 下的四张 4096 × 4096 PNG。新建 **Opaque / Default Lit** 材质 `M_Rasp`。以下连接完成后，将材质赋给网格的第一个材质槽。

| 纹理 | sRGB | 压缩与连接 |
| --- | --- | --- |
| [BaseColor](Textures/T_Rasp_BaseColor.png) | 开 | Default，RGB → Base Color |
| [Normal_DX](Textures/T_Rasp_Normal_DX.png) | 关 | Normalmap，RGB → Normal。已按 DirectX 切线空间输出，**Flip Green Channel 关闭** |
| [ORM](Textures/T_Rasp_ORM.png) | 关 | Masks，R → Ambient Occlusion，G → Roughness，B → Metallic |
| [Tissue](Textures/T_Rasp_Tissue.png) | 关 | Masks，可选。R 为相对散射强度，G 为湿润度，B 为外露组织区域 |

基础效果用前三张贴图即可。需要调节手电近景时，先观察牙龈、口缘和鳃膜。湿润差异已经进入粗糙度贴图。用 Tissue.G 做局部调整时，可从 `saturate(ORM.G - 0.05 × Tissue.G)` 试起。若采用皮肤着色模型，再按项目的散射配置使用 Tissue.R。Tissue.B 可作为受击变色遮罩。避免将整张 Tissue 接入 Emissive 或 Opacity。

## 03　动画

打开 `Animations` 下对应文件夹，选择需要的 FBX。关闭 **Import Mesh**，开启 **Import Animations**，把 **Skeleton** 设为第 1 步生成的骨架。使用 **Exported Time**，导入骨骼轨道，以 **30 fps** 采样。一个 FBX 对应一条动作。首帧为 F0，片段时长按末帧号除以 30 计算。

| 目录 | 独立动作 | 另含根运动版 | 用途 |
| --- | ---: | ---: | --- |
| Idle | 4 | 0 | 喘息、警觉、循声、四足待机 |
| Locomotion | 12 | 12 | 起停、慢行、跛行、倒退、侧移、急奔、低伏冲刺、转身、四足追行 |
| Attack | 7 | 2 | 高扫、低掠、连击、重砸、噬咬、跃扑、伏地抓袭 |
| Reaction | 8 | 1 | 前后左右、头部、左右腿受击和踉跄 |
| Special | 5 | 0 | 嘶吼、伏地、起立、两种假死复起 |
| Death | 3 | 0 | 后仰、跪落前扑、伏行失力 |
| **合计** | **39** | **15** | **54 个文件，2,595 个离散采样帧** |

- **移动组件驱动**　选择无 `_RM` 后缀的版本。普通慢行按 89.32 cm/s，急奔按 355 cm/s，四足追行按 78.33 cm/s 起调。90 度转身的偏航曲线和同步帧见[动画衔接](Docs/Transitions_zh.md)。
- **动画驱动**　选择 `_RM` 后缀的序列，开启 **Enable Root Motion**。根据状态机或蒙太奇设置 Anim Blueprint 的 **Root Motion Mode**。避免同一方向再叠加移动输入。跃扑根骨沿地面移动，身体的腾空弧线由骨盆表现。
- **死亡与复起**　死亡动作关闭循环并保持末帧。假死时可将 `DeathBack` 接 `GetUpBack` 返回站姿，或将 `DeathFront` 接 `GetUpFront` 转为四足伏姿。伏行失力有独立终姿。
- **可选高采样版**　另发的 `Rasp_UE5_120Hz.zip` 复用主包骨架，保留原时长和命中时机，调整快速落脚的帧间插值。仅在需要近景或慢放时，按扩展包说明另外手工导入。两包合计仍为同一组 39 个基础动作。

### 四个快速检查

| 操作 | 预期 |
| --- | --- |
| 播放 `AS_Rasp_Idle` | 4.8 秒，145 个采样，下颌、呼吸囊与手指都有变化，循环衔接 |
| 对比 `Walk` 与 `Walk_RM` | 前者原地，后者一周期前进 131 cm。左右以角色自身为准 |
| 连播 `WalkStart_RM → Walk_RM → WalkStop_RM` | 按原始速度、无混合损失，累计约 179.5 cm，用时约 2.77 秒 |
| 播放 `Pounce_RM` 与 `DeathFront` | 跃扑根骨前移 252 cm，命中窗口 F26–32。前扑倒地于 F74 停稳，保持至 F90 |

## 04　战斗和技术资料

- [动作索引](Docs/Clips_30.csv) 可按动作名、循环、位移或片段时长筛选。表中的 XYZ 和偏航均使用 UE 角色局部方向，X 向前，Y 向右，Z 向上。
- [事件表](Docs/Events_30.csv) 含 200 个落脚、动作提示与命中标记。命中表中的末帧包含在有效期内，按秒设置 Notify State 时使用下一个采样时刻作为结束。也提供[结构化 JSON](Docs/Animations_30.json)。
- 可在内容浏览器选择本包的移动和攻击动画，使用[可选同步标记与命中曲线脚本](Tools/Markers_zh.md)添加 36 个 Sync Marker 和 10 条攻击曲线。核对后手动保存。
- 用浏览器打开[命中轨迹调试页](Docs/AttackPreview.html)，可拖动站立或蹲伏胶囊靶，检查 7 种攻击。详见[战斗接入说明](Docs/Combat_zh.md)。该页内嵌数据，可断网使用。配套两张 CSV 和 C++ 行结构用于项目自行建立 DataTable。
- [动画衔接](Docs/Transitions_zh.md) 整理起停、失衡、四足移动、复起和通道净高。[设定与设计研究](Docs/Design_zh.md) 说明动作预兆和参考资料。[骨架表](Docs/Bones.csv) 给出每根骨的父级和参考位置。
- 主包提供可导入的网格、纹理、动画和接入数据。伤害逻辑、AI、Anim Blueprint、AnimNotify、布娃娃与场景碰撞由项目配置。批量导入与标记脚本分别执行。
- [FBX 核验](Docs/FBX_QA.json)、[网格与对称性](Docs/Mesh_QA.json)、[逐帧离地高度](Docs/Floor_30.json) 和 [Blender 回读](Docs/Blender_QA.json) 记录技术检查。解压后可用 `SHA256SUMS.txt` 核对文件。

## 05　验证范围

FBX 由 Blender 4.3.2 输出，二进制版本 7.4。用独立 ufbx 解析器检查 3 个网格与全部 54 个动画的骨架、时间与关键帧。另在 Blender 新场景导入主网格，将每个独立动画挂到同一骨架，每段抽查 5 帧的所有顶点。贴地检查覆盖三个 LOD 的全部原始采样。UE 的压缩、混合与斜坡会影响脚底接触，必要时使用足部 IK。

**未在 Unreal Editor 内实测。** Epic 文档以 FBX SDK 2020.2 为导入基准。建议先在目标版本跑完上述四项检查，再接入游戏。两份可选脚本按 UE 5.5 的 Python API 编写，分别通过 8 组和 6 组模拟测试。

[FBX 导入选项](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine) · [动画导入流程](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-animation-pipeline-in-unreal-engine) · [根运动](https://dev.epicgames.com/documentation/en-us/unreal-engine/root-motion-in-unreal-engine) · [Interchange 导入参考](https://dev.epicgames.com/documentation/en-us/unreal-engine/interchange-import-reference-in-unreal-engine)
