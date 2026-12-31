# 盐壳 V2 · 已有角色的动画更新

继续使用首版的骨架、网格和材质。先导入 `UE5/Animations` 里的 16 条主动作。它们含 8 种移动、4 种表演、3 种攻击和 1 种死亡，没有受击动作。原项目中的旧文件和蓝图引用保持原样，需要自行切换引用。

1. 先按[升级步骤](UE5/Docs/Upgrade_zh.md)在新目录试读 `AS_Saltbound_Walk.fbx`。批量导入时可改用 [Import_Animations_Only.py](UE5/Import_Animations_Only.py)，在内容浏览器中先选中原来的盐壳 Skeleton。
2. 保持角色移动组件驱动时，使用主动作，关闭 Root Motion。步行、拖步、追击的参考速度依次为 92、49、284 cm/s。更新移动速度、动画播放时间、脚步和攻击通知。
3. 由动画驱动移动时，改用 [RootMotion](RootMotion/README_zh.md) 的 8 条替代片段，再按[起步和刹停表](StartsStops/README_zh.md)接入 4 条短过渡。主动作里的攻击、待机、表演和死亡可照常使用。
4. [连续骨骼动画](Cinematic/README_zh.md)将索敌、追击、三招攻击和倒地串在一起，只用于检查动作衔接。其命中帧与单条攻击不同。

[动作和脚步](UE5/Docs/Clips_zh.md)　·　[三招攻击轨迹](UE5/Docs/AttackPaths.png)　·　[切换建议](UE5/Docs/Transitions_zh.md)　·　[锁脚曲线](UE5/Docs/FootIK_zh.md)

## 可选的根运动批量导入

完成主包或动画升级包的导入后，在内容浏览器中只选中盐壳的 **Skeleton**。通过 Unreal Editor 的 **Execute Python Script** 运行根目录的 [Import_RootMotion.py](Import_RootMotion.py)。需要开启 Python Editor Script Plugin、Editor Scripting Utilities，并保留解压目录结构。

脚本把 8 个移动版本和 4 条起停动画导入空目录 `/Game/SaltboundV2_RootMotion/Animations`，为新动画设置 **Enable Root Motion** 和 **Anim First Frame**。如果目录已有内容，脚本会停止。连续表演仍按说明单独导入。若工程用代码驱动 Actor，使用原地版即可。脚本通过了模拟接口测试，尚未在 Unreal Editor 中运行。

## 先试一个刹停

追击循环 `RM_Run` 的第 20 帧与 `RM_RunToIdle` 的第 1 帧姿态相同。进入刹停后，预留约 95 cm。第 19 帧根骨停止，手腕、爪尖和身体继续收势。第 30 帧接待机 `Idle` 的第 53 帧，两个相同姿势只播放一次。这里 F1 对应 UE 的 0 秒。

此更新使用 Saltbound 专用骨架，不适合直接选用 Manny。UE 版本目标为 5.5 的传统 FBX 导入器。已通过 Blender 与 Godot ufbx 回读，尚未在 Unreal Editor 中试导。
