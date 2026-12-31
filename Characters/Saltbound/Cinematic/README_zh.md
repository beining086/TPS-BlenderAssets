# 盐壳 02 · 连续动作参考

[AS_Saltbound_Encounter.fbx](AS_Saltbound_Encounter.fbx) 将同一名角色从发现目标到倒地的表演烘成一条连续骨骼动画。它复用三种攻击，方便在 UE 中一次试看片段间的动作衔接。单独制作玩法时请使用主包的 16 条独立动画。

## 导入 UE5

1. 使用现有盐壳 Skeleton。若工程中还没有角色，先从完整包导入 `SK_Saltbound.fbx`。
2. 在独立目录手动导入上述 FBX 为 Animation Sequence，指定同一个 Skeleton。与主网格保持一致的转换和缩放。开启 Import Animations、Import Bone Tracks，关闭 Import Mesh、Update Skeleton Reference Pose 和 Use T0 As Ref Pose。用 Exported Time，30 fps。
3. 在动画编辑器中预览位移，或在平地上让角色完整播放一轮。要由动画驱动胶囊体时，打开 **Enable Root Motion**，将 **Root Motion Root Lock** 设为 **Anim First Frame**，直接播放序列的 Animation Blueprint 选择 **Root Motion from Everything**。完整播放一轮时无需额外施加移动输入。为胶囊体预留 11.392 米行程，前面再给伸出的重爪留出空间。进入最后的倒地姿势后关闭循环并保留末帧。
4. 脚锁与腕指跟随已经烘入过渡段。首轮检查时可关闭自己工程的附加脚锁与布娃娃，避免重复处理。当前制作环境未安装 UE 编辑器，导入后请核对朝向、压缩精度和胶囊体移动。

## 在 Blender 中拆看过渡

打开主工程 `Saltbound_V2.blend`，通过 **File → Append** 进入 [Encounter_Action.blend](Encounter_Action.blend)，勾选 Fake User 以保留追加的动作。在 `Action` 下选择 `AS_Saltbound_Encounter`。选中 Armature，切到 Action Editor 选择新动作，播放范围设为 1–654。开启 Show Pose Markers 可以看到 10 处过渡起点和 6 个判定边界。该小型库只保存动作数据，直接打开时没有角色场景。

## 时间轴

从 F1 开始计数。每帧间隔为 1/30 秒。首末关键帧相距 21.767 秒。按每秒 30 个采样点计，654 个采样点约为 21.8 秒。这里的帧号对应整条演示，与单条攻击的帧号不同。

| 时点 | 演示帧 | 观察重点 |
|---|---|---|
| 1.37 秒 | F42 | 转入警觉，颈部先抬起，躯干随后伸展 |
| 3.83 秒 | F116 | 右肩垂落，左脚接住前移的重心 |
| 5.63 秒 | F170 | 步行加速进入追击 |
| 8.10 秒 | F244 | 追击制动，短暂踏步过渡到横扫 |
| 9.00 秒 | F271–277 | 回身横扫 |
| 13.10 秒 | F394–398 | 举爪重砸 |
| 17.00 秒 | F511–514 | 抢步撕咬 |
| 18.40 秒 | F553 | 手臂支撑失败，身体侧扑 |

[Take.json](Take.json) 记录各段起播位置、转接和命中窗口。[Readback.json](Readback.json) 记录 Blender 与 Godot ufbx 逐骨对照结果。该演示只含骨骼动画。可以在离线动作查看器里按 D 直接预览。
