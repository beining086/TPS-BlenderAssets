# 盐壳 02 · 根运动扩展

使用这个可选包，可以让动画的步幅和转身直接驱动角色。本包复用了 V2 的 8 个移动动作与原角色骨架，8 条的文件名都带 `RM_`。攻击、待机、表演和死亡继续使用主包。若项目用代码控制行进速度与旋转，使用主包里的原地片段就够了。

## 先试走一轮

1. 已有原版或 V2 的盐壳 Skeleton 时，在内容浏览器另建空目录，如 `/Game/SaltboundV2/RootMotion`。首次使用请先从完整包导入主网格。用手工导入流程试读 [RM_Walk](Animations/AS_Saltbound_RM_Walk.fbx)。主包的 Python 脚本用于原地动作。
2. 选择与主网格相同的 Skeleton，开启 **Import Animations** 和 **Import Bone Tracks**，关闭 **Import Mesh**、**Use T0 As Ref Pose** 和 **Update Skeleton Reference Pose**。时间范围选 **Exported Time**，30 fps。与主网格沿用同一组变换。默认开启 Convert Scene、Convert Scene Unit，关闭 Force Front XAxis，缩放 1，位移和转角为 0。
3. 在动画序列编辑器确认可见一条向前的根位移轨迹。开启 **Enable Root Motion**，将 **Root Motion Root Lock** 设为 **Anim First Frame**，关闭 **Force Root Lock**。根骨位置从原点起步。保留骨架本身的参考旋转，手工清空绑定旋转会让方向出错。
4. 在 Character 上使用 Animation Blueprint。状态机或 Blend Space 直接播放序列时，Class Defaults 中的 **Root Motion Mode** 选 **Root Motion from Everything**。仅用蒙太奇驱动根运动时，可选 **Root Motion from Montages Only** 并将片段放入 Montage。联网项目还需按项目的移动复制方案选择模式。
5. 在空旷平地上以 1 倍速完整播放一轮。由 CharacterMovement 使用提取的位移，不额外给 Actor 加一次速度、路径位移或偏航增量。暂时关闭控制器的自动朝向，避免抵消转身。检查胶囊体与角色一起向前移动约 251.47 厘米，脚掌落地时应相对地面稳定。确认后可批量导入其余 7 条。

## 预期行程

下表是无遮挡、无混合时单轮的总行程。左右以角色自身为准。每轮末帧与下一轮首帧的身体姿势相同。转身适合播一轮，若持续循环会继续旋转。

| 片段 | 时长（秒） | 行程或转角 |
|---|---:|---|
| [Walk](Animations/AS_Saltbound_RM_Walk.fbx) | 2.733 | 前进 251.47 cm |
| [Limp](Animations/AS_Saltbound_RM_Limp.fbx) | 3.600 | 前进 176.40 cm |
| [Run](Animations/AS_Saltbound_RM_Run.fbx) | 1.367 | 前进 388.13 cm |
| [Backpedal](Animations/AS_Saltbound_RM_Backpedal.fbx) | 2.600 | 后撤 179.40 cm |
| [StrafeL](Animations/AS_Saltbound_RM_StrafeL.fbx) | 2.400 | 左移 105.60 cm |
| [StrafeR](Animations/AS_Saltbound_RM_StrafeR.fbx) | 2.433 | 右移 104.63 cm |
| [TurnL](Animations/AS_Saltbound_RM_TurnL.fbx) | 1.333 | 左转 −90° |
| [TurnR](Animations/AS_Saltbound_RM_TurnR.fbx) | 1.200 | 右转 +90° |

**排查滑步和逆行**　先核对 Mesh 相对胶囊体的朝向、导入时坐标转换以及是否同时施加了移动输入。接入其他状态后，混合权重会影响根位移。主包中 [脚锁曲线](Docs/FootIK_zh.md) 的取样时间和行名仍适用，使用 `Walk` 等原短名即可。切换到攻击时要留出制动距离。

## 验证范围

[逐段数据](Docs/RootMotion.json) 记录脚步、每轮位移和烘焙检查。[双读取器回读结果](Docs/Readback.json) 对照 Blender 与 Godot ufbx 的 538 帧。全部位移都在 `root` 骨骼上，Armature 物体本身不移动。移除根运动后，所有关节位置与原地版本相差小于 0.0002 厘米。平踩测试统计双端鞋底同时距地 4.5 毫米以内、持续至少 3 个采样点的 28 段，鞋底中心相对该段首帧的最大水平偏移约 1.09 毫米。此结果不含动作切换、地形、网络或 UE 动画压缩。

当前制作环境未安装 Unreal Editor，需在项目中确认实际导入和移动效果。可参阅 [Epic Games 的根运动说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/root-motion-in-unreal-engine?application_version=5.5)。
