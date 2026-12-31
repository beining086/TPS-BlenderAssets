# 盐壳 Saltbound V2 · 保留首版角色，升级动画

适用于已导入首版 `SK_Saltbound`、保留原始 40 根骨骼和绑定姿势的项目。新版提供 16 条独立的 Animation Sequence。原有网格、骨架、材质和物理资产可继续使用。首版其他动作仍留在原位置，蓝图和蒙太奇中的引用需自行切换。

## 手工导入

1. 整包解压。打开原来的 `SK_Saltbound`，找到 **Skeleton** 字段，点击放大镜定位对应的骨架资产，记下路径。确认网格原有的导入缩放和轴向转换。
2. 在内容浏览器中新建空文件夹 `/Game/SaltboundV2_Upgrade/Animations`。仅导入解压目录下的 `Animations/AS_Saltbound_Walk.fbx`，将 **Skeleton** 指向第一步找到的骨架。选择动画导入，打开 **Import Animations** 和 **Import Bone Tracks**，关闭 **Import Mesh**、**Update Skeleton Reference Pose** 和 **Use T0 As Ref Pose**。时间范围选 **Exported Time**，默认采样率为 30 fps。
3. 导入变换沿用首版。首版默认设置为位移和旋转均为 0、缩放 1，开启 **Convert Scene** 和 **Convert Scene Unit**，关闭 **Force Front XAxis**。如出现合并骨骼失败或要求重建 Skeleton 的提示，请取消导入，核对所选骨架和导入设置。
4. 在动画编辑器里用首版网格预览新版 Walk，时长约 2.733 秒。检查脚底、下颌和右爪。确认后在相同的新文件夹内批量选择其余 15 个 FBX，沿用同一 Skeleton 和设置，选择 **Import All**。保存新生成的动画。

## 可选的 Python 批量导入

该方式一次导入全部 16 条，适用于首版默认导入变换。若先手工试过 Walk，请继续手工导入其余动作，或给脚本另选全新的空目录。脚本针对 UE 5.5 传统 FBX 工厂编写，已用模拟接口检查控制流程，尚未在 Unreal Editor 内运行。

1. 在 **Edit → Plugins** 启用 **Python Editor Script Plugin** 和 **Editor Scripting Utilities**，重启编辑器并打开关卡。保留 `Import_Animations_Only.py`、`Animations` 和 `Docs` 的相对位置。默认目标为 `/Game/SaltboundV2_Upgrade/Animations`。若目录已有内容，可先把脚本开头的 `DEST` 改为其他空目录，如 `/Game/SaltboundV2_Test/Animations`。
2. 在内容浏览器中**只选中一个首版 Skeleton 骨架资产**。不要选骨骼网格、动画、物理资产或文件夹。通过 **File → Execute Python Script** 运行解压后的 `Import_Animations_Only.py`。同时暂停其他 FBX 导入。
3. 在 **Output Log** 搜索 `Saltbound V2 |`。脚本先核对文件清单、40 个骨名及目标目录，再逐项检查新建的 AnimSequence 名称、路径、时长与骨架绑定。全部通过后才开始逐一保存新动画。脚本不执行旧资产重导入、重命名或删除操作。若中途停止，目标目录可能已有未保存或已保存的部分动画，请先排查错误，再用手工流程补齐或改用新的空目录。
4. 若包中有 `Docs/SHA256.json`，脚本会检查动画文件校验值。自己修改过的动画建议按手工流程导入。如需批量导入自己重新导出的同名二进制 FBX，可将 `VERIFY_CHECKSUMS` 设为 `False`，并同步更新 `Docs/Animations.json` 里的帧数。包内缺少校验文件时脚本会在日志中提示跳过。

UE 5.5 及以上版本可能使用 Interchange，选项位置和名称会随版本变化。若编辑器仍提供传统 FBX 工厂及对应开关，脚本会临时关闭 Interchange 的 FBX 导入功能，结束时恢复原值。若当前版本缺少工厂、无法读取参考骨架或切换失败，请使用上方手工流程，在动画导入页指定原 Skeleton。

## 切换并检查

- 先在现有 Animation Blueprint、Blend Space 或 Montage 中试换一条动画引用，通过预览后再逐步替换其他引用。可在资源选择器中检查完整路径，区分两版同名动作。
- 全部动画为原地动作，关闭 **Enable Root Motion**。平地上以 92 cm/s 播放 Walk、284 cm/s 播放 Run，播放倍率为 1。转向由 Actor 控制。死亡动作关闭循环并保持末帧。
- 新版时长、步频及命中窗口有变化。重新布置脚步通知、攻击检测和同步标记。动作数据采用从 1 开始的帧号，第 n 帧在 UE 时间轴的秒数为 `(n − 1) / 30`。可查阅[动作清单](Clips_zh.md)。
