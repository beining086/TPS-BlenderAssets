# 溺声 · RASP

溺声会沿声音逼近，双脚站立时挥臂封住走廊，压低颈背后可以改用四肢追击。颈背的软组织会在发力前鼓起。双臂的长度、网格与蒙皮权重互为镜像，左右手各有五指。体表为连成一体的变异组织，无衣物和骨甲。

[![动作库画面](Preview/Rasp_Viewer.jpg)](Preview/Rasp_Motion.mp4)

**离线查看**　保留此目录下的文件结构，双击 [Start_zh.html](Start_zh.html)。可浏览模型、转动视角、切换动作、检查命中轨迹，或直接打开 [1080p 演示](Preview/Rasp_Motion.mp4)。GitHub 文件页只显示 HTML 源码。

演示片录制后，腿根的蒙皮权重做了局部微调。检查深蹲和伏行变形时，请看 3D 检视器或最终网格。

| 目标 | 从哪里开始 |
|---|---|
| 导入 UE5 | 先导入 [SK_Rasp.fbx](Rasp_UE5/Mesh/SK_Rasp.fbx)，创建独立骨架，动画复用该骨架。见 [UE5 导入与材质](Rasp_UE5/README_zh.md) |
| 检查双臂 | [正面绑定姿势](Preview/Rasp_Bind.png) · [三个网格层级](Preview/Rasp_LOD.png) · [测量记录](Rasp_UE5/Docs/Mesh_QA.json) |
| 编辑角色 | 独立打开 [Rasp.blend](Source/Rasp.blend)，工程内已打包四张 4K 贴图。见 [编辑与导出](Source/Source_zh.md) |
| 检查攻击 | [3D 检视器](Preview/Rasp_Viewer.html) 中按 K 打开轨迹，按 J 切换命中窗口。可用 [胶囊靶场](Rasp_UE5/Docs/AttackPreview.html) 检查目标位置 |
| 选择动画 | [动作表](Rasp_UE5/Docs/Clips_30.csv) · [帧事件](Rasp_UE5/Docs/Events_30.csv) · [动作衔接](Rasp_UE5/Docs/Transitions_zh.md) · [120 Hz 版](Rasp_UE5_120Hz/README_zh.md) |
| 了解设计 | [怪物行为、造型依据与参考资料](Rasp_UE5/Docs/Design_zh.md) |

## 资产范围

- 一个 55 骨的自定义骨架，绑定高度约 213 cm。三个网格分别为 115,308、52,000 和 23,600 个三角面，共用一个材质槽。
- 39 个独立动作，含 4 个待机、12 种移动、7 种攻击、8 个受击反应、5 个特殊动作和 3 种死亡。另附 15 个根运动变体，共 54 个动画 FBX。
- 30 Hz 为基础版。120 Hz 扩展包含同一套动作，可按需另行导入。两版都使用主包骨架。
- Blender 工程的单位倍率为 0.01。建议先独立打开工程。将角色放入单位倍率为 1 的场景时，优先使用米制的 [Rasp.glb](Source/Rasp.glb) 做摆位，其预览贴图为 2K。UE5 正式导入使用 FBX 与主包贴图。
- [战斗记录表](Rasp_UE5/Docs/Combat_zh.md) 提供命中参考。AI、伤害逻辑、动画蓝图与物理资产需在目标项目中配置。可选的 UE 5.5 Python 工具仅做离线模拟测试。
- 已在 Blender 4.3.2 与 5.3.1 的后台环境核对工程，使用 ufbx 回读网格和动画。见 [5.3.1 逐帧与重新导出验证](Source/QA_Blender_5_3_1.json)。当前环境没有 Unreal Editor，尚未在目标 UE 工程内实测。

可在本目录运行 `sha256sum -c SHA256SUMS.txt` 校验内容。
