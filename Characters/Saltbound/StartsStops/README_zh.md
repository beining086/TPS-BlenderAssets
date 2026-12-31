# 盐壳 02 · 起步与刹停

这四条根运动动画把待机和匀速移动接起来。起步时，先把重量移到右腿，再让左脚迈出去。追击刹停时，右靴先落，左腿向前接住身体，最后右脚收回。根骨停下后，手腕和重爪还要摆回身体侧面。

## 导入

需要已有的盐壳 Skeleton、主包里的 `Idle` 和根运动扩展里的 `RM_Walk`、`RM_Run`。文件名都以 `AS_Saltbound_` 开头。下表的 Walk 和 Run 代表相应的根运动循环。

1. 手动将 `Animations` 中的四个 FBX 导入一个空文件夹。选择盐壳 Skeleton，开启 **Import Animations** 和 **Import Bone Tracks**，关闭 **Import Mesh**、**Update Skeleton Reference Pose**、**Use T0 As Ref Pose**。用 **Exported Time** 和 30 fps。各轴转换、单位和缩放与主网格保持一致。
2. 四个片段均设为单次播放，启用 **Enable Root Motion**，**Root Motion Root Lock** 选择 **Anim First Frame**。Walk 和 Run 循环使用相同设置，Idle 保持原地。
3. 在动画蓝图的状态机中直接播放时，Root Motion Mode 选 **Root Motion from Everything**。让 CharacterMovement 提取根位移，关闭同时叠加的人工位移。使用 Montage 时按工程的蒙太奇和复制方案设置。
4. 初次试播建议关闭附加脚锁和多余的惯性混合，在平地上检查。两边的端点已对齐，可先用零过渡时长检查源动作。根据项目实际帧率与压缩效果，再决定是否补少量混合。

## 相位和距离

每条动画从 F1 开始。F1 对应引擎时间 0 秒，Fn 对应 (n − 1) / 30 秒。开始时，原片段和起停动画的第一帧重合。结束时，起停动画的最后一帧和目标片段表中指定的那一帧重合。同一姿势只采样一次。

| 文件 | 开始时的姿势 | 接回的姿势 | 时长 | 前移 |
|---|---|---|---:|---:|
| [步行起步](Animations/AS_Saltbound_RM_IdleToWalk.fbx) | Idle F34 | Walk F30 | 0.933 秒 | 55.20 cm |
| [步行停下](Animations/AS_Saltbound_RM_WalkToIdle.fbx) | Walk F43 | Idle F48 | 1.000 秒 | 49.07 cm |
| [快速起步](Animations/AS_Saltbound_RM_IdleToRun.fbx) | Idle F33 | Run F21 | 0.800 秒 | 118.33 cm |
| [追击刹停](Animations/AS_Saltbound_RM_RunToIdle.fbx) | Run F20 | Idle F53 | 0.967 秒 | 94.67 cm |

### 复现快速起步与制动

1. 以 1 倍速播放 Idle，到 F33 切入 IdleToRun。到 F25，Run 从 F21 接上，目标序列的 **Start Position** 为 0.6667 秒。
2. 从 F21 向前推进 81 个采样间隔，按 41 个间隔的周期回绕。此时到达 Run F20。播放 RunToIdle，预留约 95 cm 的制动距离。待机姿势接在 Idle F53，即 1.7333 秒处。
3. 这一遍实际前移约 9.798 米。若是 AI 在任意时刻要求停车，还要预留到达下一次 F20 的行程。必须立即停下时，优先保证碰撞和玩法响应，用工程自己的制动、惯性混合和锁脚补偿。
4. 状态机按时间推进时，越过切换点的剩余时间要带入下一段。比如跨过匹配帧 0.01 秒，应在目标 Start Position 上加 0.01 秒。预览已经把相邻的重复帧合并。

[Playback.json](Docs/Playback.json) 给出每一段的起播帧、秒数和起停演示顺序，`preview.routes` 内相邻段的 `end` 与 `start` 共享一个采样点。步行演示实际前移 3.956 米。

## 蓝图可读的曲线

可选的 [Movement.csv](Docs/Movement.csv) 按 **Curve Table** 导入，选择 **Linear**。每个动作有七行，用 `RunToIdle` 等短名作为前缀，横轴为片段本地时间，单位为秒。四条动作共 28 行。较短的片段在末尾用最终值补齐，按各自片长读取。

| 以 RunToIdle 为例 | 用途 |
|---|---|
| `RunToIdle_Travel` 和 `RunToIdle_Remaining` | 已走过和剩余的距离，厘米。可用来判断何时需要预留停步空间。 |
| `RunToIdle_Speed` | 设计速度，厘米/秒。根运动已烘入 FBX，重复驱动 Actor 将造成滑步。 |
| `RunToIdle_Lock_L` 和 `RunToIdle_Lock_R` | 外加脚锁的参考权重，范围 0 到 1。 |
| `RunToIdle_Pivot_L` 和 `RunToIdle_Pivot_R` | −1 为脚跟，0 为平踩，+1 为前掌。权重较小时忽略支点。 |

## 修改和检查

在主工程 `Saltbound_V2.blend` 里，用 **File → Append** 从 [StartsStops_Actions.blend](StartsStops_Actions.blend) 的 Action 目录追加动作。选中 Armature 后在 Action Editor 查看。若准备保存未分配的动作，在导入时启用 Fake User 或点亮动作旁的盾牌图标。这个小型动作库不包含网格。

[运动检查](Docs/MotionCheck.json) 对照完整步态，测量首尾衔接、靴底接触和关节变化。[回读报告](Docs/Readback.json) 记录动作库、Blender 和 Godot ufbx 的读回结果。[校验值](Docs/SHA256.json) 对应本文件夹中的交付文件。当前环境没有 Unreal Editor，工程中的动画压缩、移动组件、坡面和混合设置还需实际确认。
