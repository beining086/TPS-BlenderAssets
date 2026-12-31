# 盐壳 02 · 动作与事件

按演示片和离线查看器的顺序排列。文件名共用前缀 `AS_Saltbound_`。这里的帧号从 1 起算，F1 对应 UE 的 0 秒。帧 n 的时间是 `(n − 1) / 30` 秒。

橙色区间为建议判定窗口。下表列出起止采样帧，包含末帧。若按半开时间区间编写逻辑，允许 `(开始帧 − 1) / 30 ≤ t < 结束帧 / 30`。按帧检测时，也要覆盖两次采样之间扫过的空间。FBX 内没有绑到特定蓝图的伤害或脚步通知。

## 攻击

| 演示片起点 | 动作与 FBX | 帧数 | 时长（秒） | 循环 | 驱动与事件 |
|---|---|---:|---:|:---:|---|
| 00:00.00 | [回身横扫 · Swipe](../Animations/AS_Saltbound_Swipe.fbx) | 74 | 2.433 | 否 | 判定 F23–29（采样点 0.733–0.933 秒） · 右 F22、左 F33、左 F46、右 F63 |
| 00:02.47 | [举爪重砸 · Slam](../Animations/AS_Saltbound_Slam.fbx) | 95 | 3.133 | 否 | 判定 F38–42（采样点 1.233–1.367 秒） · 右 F35、左 F47、左 F69、右 F82 |
| 00:05.63 | [抢步撕咬 · Bite](../Animations/AS_Saltbound_Bite.fbx) | 78 | 2.567 | 否 | 判定 F26–29（采样点 0.833–0.933 秒） · 左 F23、右 F32、右 F51、左 F65 |

## 移动

| 演示片起点 | 动作与 FBX | 帧数 | 时长（秒） | 循环 | 驱动与事件 |
|---|---|---:|---:|:---:|---|
| 00:08.23 | [失衡逼近 · Walk](../Animations/AS_Saltbound_Walk.fbx) | 83 | 2.733 | 是 | 92 cm/s · 右 F1、左 F19、右 F44、左 F59 |
| 00:13.73 | [滞足拖行 · Limp](../Animations/AS_Saltbound_Limp.fbx) | 109 | 3.600 | 是 | 49 cm/s · 右 F1、左 F18、右 F52、左 F66 |
| 00:17.37 | [抢步追击 · Run](../Animations/AS_Saltbound_Run.fbx) | 42 | 1.367 | 是 | 284 cm/s · 右 F1、左 F11、右 F22、左 F31 |
| 00:20.13 | [探步后撤 · Backpedal](../Animations/AS_Saltbound_Backpedal.fbx) | 79 | 2.600 | 是 | 69 cm/s · 右 F1、左 F22、右 F40、左 F62 |
| 00:22.77 | [左移包抄 · StrafeL](../Animations/AS_Saltbound_StrafeL.fbx) | 73 | 2.400 | 是 | 44 cm/s · 左 F1、右 F16、左 F37、右 F52 |
| 00:25.20 | [压肩右移 · StrafeR](../Animations/AS_Saltbound_StrafeR.fbx) | 74 | 2.433 | 是 | 43 cm/s · 右 F1、左 F18、右 F40、左 F55 |
| 00:27.67 | [循声左转 · TurnL](../Animations/AS_Saltbound_TurnL.fbx) | 41 | 1.333 | 是 | Actor 偏航 -90° · 右 F1、左 F18 |
| 00:29.03 | [探肩右转 · TurnR](../Animations/AS_Saltbound_TurnR.fbx) | 37 | 1.200 | 是 | Actor 偏航 +90° · 左 F1、右 F18 |

## 表演

| 演示片起点 | 动作与 FBX | 帧数 | 时长（秒） | 循环 | 驱动与事件 |
|---|---|---:|---:|:---:|---|
| 00:30.27 | [喘息待机 · Idle](../Animations/AS_Saltbound_Idle.fbx) | 165 | 5.467 | 是 | 两次不等长的呼吸，拇指先松，指尖抽紧，重肩随呼气下坠。 |
| 00:35.77 | [侧耳寻声 · Search](../Animations/AS_Saltbound_Search.fbx) | 129 | 4.267 | 否 | 右 F42、右 F97 |
| 00:40.07 | [无绳收缆 · Haul](../Animations/AS_Saltbound_Haul.fbx) | 119 | 3.933 | 否 | 打捞工的习惯动作。左手抓住虚空，依次作出长拉与短拽。 |
| 00:44.03 | [惊觉嘶吼 · Alert](../Animations/AS_Saltbound_Alert.fbx) | 83 | 2.733 | 否 | 由低伏到仰头嘶叫，再朝目标压低身体。 |

## 死亡

| 演示片起点 | 动作与 FBX | 帧数 | 时长（秒） | 循环 | 驱动与事件 |
|---|---|---:|---:|:---:|---|
| 00:46.80 | [失衡侧扑 · DeathFront](../Animations/AS_Saltbound_DeathFront.fbx) | 78 | 2.567 | 否 | 右腿失去支撑。钩爪刮地，左手撑地失败，胸腹着地后侧脸贴地。末帧保持。 |

## 试播要点

- 先关掉 Root Motion。步行、奔跑和横移由角色移动组件推进，转向时按表中的偏航角驱动 Actor。循环片段首尾姿态相同，建议先在平地按原速调试。
- 全动作演示片中的 Walk 和 Run 各播放两轮，第二轮切换观察方向。帧号会回到 F1。死亡末端多显示 20 帧，导入的 DeathFront 共 78 个采样帧，进入死亡状态后请保持末帧。
- 横扫、砸击检测三根长爪的末端。扑咬用下颌检测，左手先行抓取时无需判伤。可参考[三招轨迹图](AttackPaths.png)。
- [衔接建议](Transitions_zh.md)列出起步相位、转向、跑动制动与攻击收招的样例。移动速度和脚步标记需与首版分开设置。[脚锁曲线](FootIK_zh.md)提供每帧的左右支撑参考。

## 参数表

[Animations.json](Animations.json) 保存每条动作的脚步、判定窗口与表演备注。`steps` 包含帧号和落脚侧，l 表示左，r 表示右。`hits` 的每组两个数字都是从 1 起算的帧号。

[ClipData.csv](ClipData.csv) 使用第一列为行名。建立自定义 Data Table 时，将 FrameCount、HitStartFrame、HitEndFrame 设为整数，Looping 设为布尔，其余字段设为浮点数。命中起止均为 0 表示无判定窗口。
