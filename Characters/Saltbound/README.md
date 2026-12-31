# 盐壳 · Saltbound V2

盐壳原本是打捞工。右臂变成了三齿重钩，左手仍然会在空中抓绳。走路时先把重量压到支撑腿，肩膀和手腕跟着迈步下沉。急停时脚先刹住，爪尖继续向前摆，最后才收回体侧。

## 先看动作

| 文件 | 观察重点 |
|---|---|
| [首版与新版步态对照](Saltbound_V2_Gait.mp4) | 同一网格、机位与播放倍率。左边是首版，右边是新版。下方曲线记录骨盆高度。 |
| [起步和刹停](Saltbound_V2_StartsStops.mp4) | 待机接步行、刹停，6.5 秒开始追击起停。两侧同步显示正面和侧面。 |
| [三招原速与慢放](Saltbound_V2_Attacks.mp4) | 横扫转胯、砸地后屈肘缓冲、撕咬前先抓取。 |
| [16 条动作逐条预览](Saltbound_V2_Motion.mp4) | 可按章节跳转。0 秒开始攻击，8.23 秒移动，30.27 秒表演，46.8 秒死亡。 |
| [交互查看器](Saltbound_V2_Viewer.html) | 在本地新版 Chrome、Edge 或 Safari 中打开。需要 WebGL 2 和图形加速。单个 HTML 已内嵌角色、贴图及动作，不需联网。 |

查看器里，**W** 播放步行起停，**S** 播放追击起停，**D** 播放约 21.8 秒的连续动作。**B** 显示骨架和靴底支撑。空格暂停，左右键逐帧，上下键切换主动作。拖动旋转，右键平移，滚轮缩放，按 R 复位。支持四分之一速与半速。橙色时间段表示建议的攻击判定范围。

所有预览采用实际角色网格和骨骼动画。查看器为控制体积压缩了贴图。引擎导入请用 `UE5/Textures` 的 4K 原图。

## 按工程选择文件

| 用途 | 入口 | 内容 |
|---|---|---|
| 第一次导入 | [UE5 角色主包](UE5/README_zh.md) | 主网格、2 级可选 LOD、3 张贴图、16 条原地动画、手动流程及可选 Python 脚本 |
| 已有首版角色 | [只换动画](README_Update_zh.md) | 保留原骨架、网格、材质。新版动作导入新目录，按需更换引用。 |
| 由根骨控制移动 | [根运动设置](RootMotion/README_zh.md) | 8 个移动动作的根运动版本，复用已有步态。用它们替换原地移动时，避免额外叠加 Actor 位移。 |
| 由待机进入行走、追击，再停下 | [4 条起停动作](StartsStops/README_zh.md) | 独立 Root Motion FBX、动作库、对接帧、位移、剩余距离、速度和左右脚锁曲线 |
| 连续检查 10 处动作切换 | [完整表演](Cinematic/README_zh.md) | 单条骨骼动画，654 个采样点，沿前方行进 11.392 米。复用同一组攻击和死亡。 |
| 直接修改关键帧 | [Blender 主工程](Saltbound_V2.blend) | 角色网格和骨架两个对象，贴图已打包，含 16 条主动作、42 个脚步标记和 6 个攻击边界标记。 |

导入时从 `UE5/Mesh/SK_Saltbound.fbx` 创建专用 Skeleton。角色参考高度约 202 cm，40 根骨骼，单根骨 `root`。单条动画与网格分文件保存。完整包中的 `work` 供重建和测试，不需要导入项目。

## 可选的根运动批量导入

完成主包或动画升级包的导入后，在内容浏览器中只选中盐壳的 **Skeleton**。通过 Unreal Editor 的 **Execute Python Script** 运行根目录的 [Import_RootMotion.py](Import_RootMotion.py)。需要开启 Python Editor Script Plugin、Editor Scripting Utilities，并保留解压目录结构。

脚本把 8 个移动版本和 4 条起停动画导入空目录 `/Game/SaltboundV2_RootMotion/Animations`，为新动画设置 **Enable Root Motion** 和 **Anim First Frame**。如果目录已有内容，脚本会停止。连续表演仍按说明单独导入。若工程用代码驱动 Actor，使用原地版即可。脚本通过了模拟接口测试，尚未在 Unreal Editor 中运行。

## 动作设计

主包只有三招攻击，各自使用一段完整的蓄力、出手、回收。没有受击、爬起或其他倒地变体。下表的帧号以 F1 为第一帧，对应引擎时间 0 秒。

| 动作 | 建议判定帧 | 肢体分工 |
|---|---|---|
| [回身横扫](UE5/Animations/AS_Saltbound_Swipe.fbx) | F23–29 | 右脚踩实后转胯带肩，前臂走横弧，左臂反向配重。 |
| [举爪重砸](UE5/Animations/AS_Saltbound_Slam.fbx) | F38–42 | 重爪举过头顶，躯干向下折，爪尖短暂停地，肘肩随后卸力。 |
| [抢步撕咬](UE5/Animations/AS_Saltbound_Bite.fbx) | F26–29 | 左手伸出抓取，颈部前探，合颌后侧向撕扯。判定跟随下颌。 |
| [失衡侧扑](UE5/Animations/AS_Saltbound_DeathFront.fbx) | 无 | 右腿失去支撑，重爪触地，左手撑地滑脱，躯干和头依次落下。到末帧后保持。 |

8 个移动片段包括逼近、拖行、追击、后撤、左右横移和左右转身。4 个表演片段包括待机、寻声、收缆与警觉。原地 Walk、Limp、Run 的参考速度分别为 92、49、284 cm/s。非匀速条件下，应根据实际位移调整步相并检查支撑脚。

[完整帧表](UE5/Docs/Clips_zh.md)　·　[攻击轨迹](UE5/Docs/AttackPaths.png)　·　[过渡与制动](UE5/Docs/Transitions_zh.md)　·　[脚锁参考](UE5/Docs/FootIK_zh.md)　·　[角色设定与研究依据](UE5/Docs/Design_zh.md)

## 编辑与验证

在 Blender 4.3.2 中打开主工程，选中 Armature，在底部 Action Editor 切换动作，将播放范围设为 1 到动作表里的末帧。打开视口右上角的 Overlays 可查看骨架。要追加独立动作，请按起停或连续动作说明，从相应小型库的 Action 目录选择数据并保留 Fake User。

已用 Blender 及 Godot ufbx 回读 32 个导入用 FBX。其中有 3 个网格、16 个原地片段、8 个根运动版本、4 条起停过渡和 1 条连续表演。主动作共 1,359 帧，9 个循环首尾对齐。平地对照中，8 种匀速移动和转身的 28 段平踩，鞋底中心最大偏移约 1.09 mm。四条新起停动作中，10 段平踩的最大漂移约 0.49 mm。两项统计都排除了摆腿、刻意拖步和脚跟转前掌的阶段。

主动作以 60 Hz 检查插值时，最大地面穿入约 2.31 mm，出现在失衡侧扑左拇指触地时。独立片段在游戏中直接混合仍可能滑步，按过渡样例与脚锁曲线起调。导入脚本面向 UE 5.5 传统 FBX 流程，已用模拟接口检查。当前制作环境没有 Unreal Editor，目标工程的骨骼朝向、压缩和实际移动仍需试播。包内不含关卡、特效、音频、AI 蓝图和项目专用伤害逻辑。

[网格与动作回读](UE5/Docs/Readback.json)　·　[起停检查](StartsStops/Docs/MotionCheck.json)　·　[骨骼与网格清单](work/qa/Contents.json)　·　[重建与检查](BUILD_zh.md)
