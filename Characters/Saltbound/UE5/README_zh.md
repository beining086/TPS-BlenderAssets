# 盐壳 · Saltbound 02

一名还在收缆的打捞工，右臂已经长成一把三齿搭钩。重爪改变了他走路时的重心，也决定了他挥空后需要多少时间才能收回手臂。

本包包含 1 个主骨骼网格、2 个可选 LOD、3 张 4096 × 4096 贴图和 16 条 30 fps 的独立骨骼动画。新旧版角色共用骨架。

## 先导入，再检查动作

| 项目现状 | 操作 |
|---|---|
| 首次使用盐壳 | 解压整个目录。按[完整导入说明](Docs/Import_zh.md)导入 [SK_Saltbound.fbx](Mesh/SK_Saltbound.fbx)，创建专用 Skeleton。批量导入动作时指定同一个 Skeleton。 |
| 已有首版角色 | 保留原网格和材质。[只升级动画](Docs/Upgrade_zh.md)，在空目录导入新版 FBX，切换蓝图中的动画引用。 |
| 需要批量导入 | 全新角色使用 [Import_Saltbound.py](Import_Saltbound.py)。仅升级动画使用 [Import_Animations_Only.py](Import_Animations_Only.py)。先读相应说明，两者择一。 |

优先预览 `Idle`、`Walk`、`Swipe` 和 `DeathFront`。确认比例、朝向和落脚高度后，再加入其他动作。脚步和攻击窗口从 F1 起算。根骨固定，前进、后撤、横移与转向通过 Actor 驱动。

## 动画

| 类型 | 数量 | 片段 |
|---|---:|---|
| 攻击 | 3 | 回身横扫、举爪重砸、抢步撕咬 |
| 移动 | 8 | 失衡逼近、滞足拖行、抢步追击、探步后撤、左右横移、左右转身 |
| 表演 | 4 | 喘息待机、侧耳寻声、无绳收缆、惊觉嘶吼 |
| 死亡 | 1 | 失衡侧扑，保持末帧 |

[动作与事件表](Docs/Clips_zh.md)　·　[衔接与制动](Docs/Transitions_zh.md)　·　[脚锁曲线](Docs/FootIK_zh.md)　·　[攻击轨迹](Docs/AttackPaths.png)　·　[角色设定与参考](Docs/Design_zh.md)

## 网格与材质

- 角色参考姿势高约 202 cm。40 根骨骼，单根骨 `root`，每顶点最多 4 个权重。主网格 100,406 三角面，可选 LOD1 为 49,198，LOD2 为 22,374。
- 共用一个材质槽。BaseColor 开启 sRGB。法线为 DirectX，选择 Normalmap 压缩。ORM 使用 Masks 预设并关闭 sRGB，红、绿、蓝依次为环境遮蔽、粗糙度、金属度。
- 交付形式为 FBX / PNG 和可选的 UE Python 脚本。蓝图、伤害、物理资产调校、声音和 Anim Notify 需在项目中配置。

## 验证

[Blender 逐帧回读](Docs/Readback.json)　·　[Godot ufbx 独立读取](Docs/Ufbx.json)　·　[文件校验值](Docs/SHA256.json)

两种读取器均检查了 19 个 FBX。Blender 对照了 1,359 个烘焙帧、新旧骨架和 9 组循环接缝。UE 导入脚本以 5.5 传统 FBX 导入器为目标。当前制作环境未安装 Unreal Editor，需在目标工程确认实际导入、动画压缩和材质效果。
