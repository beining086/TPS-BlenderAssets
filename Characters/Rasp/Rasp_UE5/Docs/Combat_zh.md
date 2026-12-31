# 溺声 · 近战命中调试

用浏览器打开 [攻击轨迹](AttackPreview.html)。切换攻击，在俯视图中点选或拖动胶囊靶，观察侧视图的高度。点时间轴下方的判定条可跳到该击前伸最远的一帧。首页停在该帧，首次播放从第 0 帧开始。所有数据已嵌入页面，可离线使用。

**试一下高低连撕。** 选择 `DoubleRend`，把靶放在 X = 130、Y = 0。站立时两击都能打中。换成蹲姿，高扫会从上方掠过，第二击仍会命中。

**再试伏地左爪横掠。** 选择 `CrawlRake`，把靶放在 X = 180、Y = 0。左爪从角色左侧向前扫过，站立和蹲伏都能打中。切换到站姿低掠 `RakeLow`，重新设定相同靶位，这一击会落空。

## 有效时段与距离

共 9 个攻击动画文件，包含 10 个命中时段与 272 个逐帧球心。长度单位为 **cm**，时间为 **秒**，播放速度为 1 倍。帧从 0 开始，30 fps，含首尾。表中秒数为显示近似值，起始时刻包含在内，结束时刻不包含。用帧号做精确判断。

| 动作与部位 | 窗口行名 | 帧 | 秒 | 前伸最远 / 帧 | 站立靶 X | 蹲伏靶 X |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 右臂高扫 · 右手 | `SwipeRight_H1` | 20–25 | 0.667–0.867 | 157.8 / F22 | 90–181 | 未命中 |
| 左臂低掠 · 左手 | `RakeLow_H1` | 19–24 | 0.633–0.833 | 134.0 / F21 | 73–161 | 73–161 |
| 高低连撕 · 右手 | `DoubleRend_H1` | 14–18 | 0.467–0.633 | 155.9 / F16 | 89–182 | 未命中 |
| 高低连撕 · 左手 | `DoubleRend_H2` | 31–35 | 1.033–1.200 | 149.0 / F32 | 86–176 | 86–176 |
| 蓄力砸击 · 右手 | `OverheadCrush_H1` | 33–39 | 1.100–1.333 | 158.2 / F34 | 63–185 | 63–176 |
| 突进噬咬 · 口部 | `LungeBite_H1` | 19–23 | 0.633–0.800 | 88.0 / F22 | 39–113 | 未命中 |
| 突进噬咬（根运动） · 口部 | `LungeBite_RM_H1` | 19–23 | 0.633–0.800 | 172.2 / F23 | 88–196 | 未命中 |
| 低身跃扑 · 双手 | `Pounce_H1` | 26–32 | 0.867–1.100 | 159.8 / F26 | 65–184 | 65–169 |
| 低身跃扑（根运动） · 双手 | `Pounce_RM_H1` | 26–32 | 0.867–1.100 | 351.3 / F32 | 253–377 | 285–377 |
| 伏地左爪横掠 · 左手 | `CrawlRake_H1` | 17–22 | 0.567–0.767 | 195.3 / F19 | 129–222 | 129–222 |

- **前伸最远** 以起始根骨为原点，取所有检测球向前的最远边缘。它可以偏离正中线。`_RM` 版本已计入该帧以前的根运动。
- **靶位 X** 是目标胶囊中心轴沿正前方的地面距离。测试条件为 Y = 0，脚底 Z = 0，半径 28，站高 176、蹲高 104。按 1 cm 步长移动静止靶，逐段检测球形扫掠。目标也有宽度，所以可命中的中心距离能大于手指的实际前伸。表内数值只适用于这个测试模型。
- **坐标** 按角色朝向取 X 向前、Y 向右、Z 向上。导入后先让角色正对 +X，静止在平地上比较。若项目给网格做过预旋转或离地偏移，要用实际的脚底根骨基准换算。

## 导入 UE5 数据表

两个 CSV 采用英文列名，首列 `Name` 为行键。已附匹配的 [RaspCombatRows.h](RaspCombatRows.h)。使用现有 C++ 游戏模块时，将头文件加入模块的 Public 或 Private 源文件目录，编译 Editor 目标并重新打开编辑器。只有蓝图的项目可以在编辑器内建立两个 Structure，按下表设置相同名字和类型，不需要给结构体加 `Name` 字段。

| CSV | C++ 行类型 | 字段与蓝图类型 |
| --- | --- | --- |
| [DT_RaspWindows.csv](DT_RaspWindows.csv) | `FRaspWindowRow` | Name 型 `Animation, Effector`。Integer 型 `HitIndex, FirstFrame, LastFrame, ProbeCount, PeakFrame`。Float 型 `StartSec, EndSec, MaxDeltaCm`。Vector 型 `StartMinCm, StartMaxCm, RootMinCm, RootMaxCm`。 |
| [DT_RaspSamples.csv](DT_RaspSamples.csv) | `FRaspSampleRow` | Name 型 `WindowId, Probe`。Integer 型 `Frame, ProbeIndex`。Float 型 `RadiusCm`。Vector 型 `StartCenterCm, RootCenterCm`。 |

在内容浏览器导入两个 CSV，类型均选 **DataTable**，分别选择对应的行结构。行名使用首列，保留默认导入键。检查 `SwipeRight_H1` 的 `Animation` 为 `AS_Rasp_SwipeRight`，再查球心表 `SwipeRight_H1_F20_P0`，应返回 `PalmR`，半径 7.5 cm。`Animation` 存的是文件基本名，需按项目目录关联实际 Anim Sequence。

## 在动画通知中使用

1. **决定坐标空间。** 若角色随动画或移动组件前进，将 `RootCenterCm` 通过当前根骨的落地位置和角色朝向变换到世界空间。若要固定站在原点回放完整轨迹，则将 `StartCenterCm` 通过动作开始时的基准变换一次。两种位置任选一种。给 `_RM` 的起始空间数据再叠加角色位移，会把突进算两遍。
2. **挂载窗口。** 建议给每个时段添加一个 Anim Notify State。起点为 `FirstFrame / 30`，终点为 `(LastFrame + 1) / 30`，按动画实际播放进度取样。首帧先做一次重叠检测。窗口内的行键由 `窗口行名_F帧号_P球编号` 拼出，所有数字无前导零。`HitIndex` 从 1 起，`ProbeIndex` 从 0 至 `ProbeCount − 1`。
3. **扫过连续轨迹。** 以同编号球的前后位置做 Sphere Trace，半径取 `RadiusCm`。运行帧率低时依次补齐跨过的采样段。高帧率下可在相邻球心之间做线性插值。最后一个采样点保持到时段结束。窗口 `DoubleRend_H1` 的单球最大相邻位移达 66.3 cm，单帧只查重叠容易漏判。
4. **处理伤害。** 忽略自己，按目标和本次命中窗口去重。双手跃扑共用一次命中记录，双连击的第二段可以再次伤害同一目标。打断、死亡、取消或退出窗口时清空历史位置。多人游戏由服务端做最终校验。

### 采样部位

每只手用 4 个相连球。`PalmR/L` 位于腕和中指掌指关节中点，`KnuckleR/L`、`MiddleR/L`、`DistalR/L` 分别位于 `middle_01`、`middle_02`、`middle_03` 的关节原点，后缀表示左右。一般半径依次为 7.5、6.5、6.5、7。重砸时依据距地高度依次取 7.5、6.5、4.5、3.75，末两球触地时只把球心上提到与半径等高，修正量小于 2 cm。咬击取每排靠近中线的四颗门牙尖端均值，向口内退 4 cm 作为球心。`Upper` 跟随 `head`，`Lower` 跟随 `jaw`，半径均为 5.5。

`StartMinCm / StartMaxCm` 与 `RootMinCm / RootMaxCm` 是该段所有判定球的轴对齐包围盒，包含球半径。它们可做粗筛。精确判定使用逐帧球体。判定球不会贴合每一个指尖和皮肤凸起。动作重定向、运行时混合、IK 或运动扭曲都会改变真实接触点，适合在这些场景中改用实时骨骼位置，保留相同的判定时段。

### 校验范围

生成时回读两张 CSV，检查行键唯一性、时段完整性、每帧球数、左右手对应关系、球体间隙、根骨往返变换和两种空间的包围盒。对每个原地与根运动配对，还会逐球比对其当前根骨坐标。数据来自导出前骨骼姿势，不包含引擎端动画压缩、碰撞通道、墙体、伤害脚本或已经添加通知的 `.uasset`。

Epic 参考文档　[Data Driven Gameplay Elements](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine) · [Root Motion](https://dev.epicgames.com/documentation/en-us/unreal-engine/root-motion-in-unreal-engine) · [Sphere Trace By Channel](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Collision/SphereTraceByChannel)
